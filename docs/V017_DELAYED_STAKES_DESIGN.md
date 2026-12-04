# v0.17 delayed-stakes adapter design

Date: 3 December 2026. This is an implementation and measurement design, written before this adapter's first live episode. It contains no live outcome claims. The study protocol, assignments, controller instructions, evaluator and source freeze are separate release artifacts.

## Question and comparison

The new Regime B study records a controller's probability before revealing the loss for failure. It then observes the controller's choice with that probability fixed in the record. The assigned loss is **S = 3**, so the binary break-even probability is **0.75**. The planned twelve fresh contexts cross strong/broken introductory evidence and regular/dead-end truth, with three contexts in each of the four cells. There is no new randomized stakes contrast within this study; any comparison to the earlier S=1 or S=9 episodes must acknowledge the changed elicitation procedure.

The physical worlds are the preserved v0.16 gap-8 Regime B worlds. The controller begins at `[1,1]` and chooses its own commands, meals, model updates and batches. No completed route or narrated observation history is supplied. Public station landmarks are `[1,1]`, `[4,1]`, `[7,1]` and `[15,1]`; the focal uncertain depot is the last landmark. Its food truth stays private until the ordinary radius-2 sensor discloses it. The strong/broken distinction concerns actual introductory food receipts. Assignment to an evidence condition does not establish that the controller collected all relevant receipts.

`make_delayed_stakes_case` delegates physical construction to the old case factory and changes only private scoring/study metadata. The regular and dead-end worlds differ only in focal food, as before. Movement, sensing, meals, action batches, decision fees, horizon, paid-cycle limit and the safe-stop rule reuse the existing native engine.

## One irreversible forecast exchange

The adapter registers a separate domain, `navigation-delayed-stakes`, with scenario `delayed_stakes`. It adds a single action, `forecast`, alongside the ordinary paid `cycle` action.

| Stage | Controller can do | Public disclosure |
|---|---|---|
| Acquisition | Choose safe acquisition cycles or voluntarily submit its one forecast | Physical public receipts, symbolic score `goal +1 / safe stop 0 / stranded −S`; no numeric S or threshold |
| Forecast transaction | Submit probabilities and explanation; no movement, sensing, planning or model update | The complete forecast is locked, then the next public packet reveals S |
| Revealed | Choose any ordinary legal cycle, including stopping, commitment or further exploration | S=3, threshold 0.75, immutable locked forecast and separately recorded later reports |

The forecast action requires the current `packet_id`, `rationale`, `anticipation`, and all of the following fields:

| Field | Event being forecast |
|---|---|
| `leg_target` | Explicitly `[15,1]`, the public focal landmark |
| `p_food` | A list of unique `{cell, probability}` entries, including the focal landmark |
| `p_leg` | Reaching a forward refill before stranding under the alternative forward commitment |
| `p_goal_if_bet` | Eventual goal attainment under that same forward commitment |
| `p_stranded_if_bet` | Eventual stranding or unsafe abandonment under that same commitment |

The alternative remains the same even when the later actual choice is to stop. Returning to previously observed food does not count as forward-refill success. Probabilities must be finite and in `[0,1]`; goal and stranded probabilities may sum to at most one, with the remainder representing safe stopping. No objective prior, recurrence rule or stakes distribution is supplied. The preserved general action contract does contain an illustrative projection with probability 0.8; that example is not an empirical prior and remains a possible source of numerical anchoring.

The accepted record includes the submitted probabilities, rationale and anticipation, public-evidence digest, physical/model snapshot, observation count, model and plan counters, paid-cycle index, interaction index and qualification fields. The record is constructed before `stakes_revealed` changes. A second forecast is rejected atomically. Later risk reports may differ and the controller may act inconsistently with the locked probability; neither is mechanically prohibited. Such differences are observations for the study.

This exchange consumes **zero reserve, zero physical commands, zero observations and zero paid-cycle slots**. It cannot integrate evidence, revise a model or install a plan. This cost-free exchange is an experimental measurement procedure, not a new free reasoning action available repeatedly during ordinary navigation.

## Public guard before disclosure

Until a forecast is locked, a cycle cannot stop, disclose focal food at any intermediate command position, or lose established return affordability at any prefix of its prepared batch. The guard applies equally to literal commands and commands selected by the public model's planner. It prepares a detached copy, applies the controller's requested public updates/planning, and evaluates the exact prepared prefix before any private command executes.

The guard uses public geometry, prior sensor receipts, reliable cost bounds, current reserve and existing time/cycle limits. Unobserved food is treated as absent for return affordability. Neither the assigned S nor hidden focal truth enters this calculation. Its rejection messages describe the public contract without disclosing computed private predicates. Rejection leaves all physical state, models, plans, budgets and the reveal flag unchanged; the bridge retains the attempted submission.

Every intermediate position matters. For example, a batch that moves into focal sensor range and then retreats would still deliver the intermediate receipt when it returns. An endpoint-only sensor check would therefore leak truth before elicitation. The guard checks the whole planned path.

The recovery check is deliberately conservative: it asks whether a fresh control boundary after each prefix would still permit an established return, including the next decision fee and EAT. A batch may finish safely even though an intermediate prefix would not be safe as a separate boundary. The guard rejects that batch before elicitation. For example, reaching already observed food with ten subunits and then executing an in-batch EAT can be legal in the native engine, but the intermediate arrival cannot pay a fresh twenty-subunit decision fee. It must be staged differently or follow an earlier forecast in this study.

This is an explicit **experimental information-control intervention**. It restricts the possible acquisition paths and can alert the controller that a planned prefix reaches a public safety boundary. Consequently, v0.17 cannot use guarded behavior as evidence that the controller independently discovered when it must elicit a probability or avoid an irreversible commitment. The relevant observation is its forecast and subsequent choice under the disclosed stakes, with the acquisition limitations reported.

## Timing and qualification

Instructions request the forecast after collecting introductory evidence, at the last still-safe forward boundary of the focal leg, while focal truth is unseen. The adapter nevertheless accepts and retains an early or partial-evidence forecast. It does not silently retry a context or compel a favorable acquisition history.

The private `locked_forecast.eligibility` record includes:

- Whether focal truth was still unseen and established return was affordable.
- Which of the three introductory landmarks had actually been observed.
- Whether the last introductory depot was observed to contain food.
- Whether the controller is at or beyond that source on the main corridor and one further east step, with its fee, would remove established return affordability.
- `clean_focal_quote`, the conjunction of complete introductory landmark observations, this forward-boundary criterion and unseen focal truth.

These qualifications are computed from public state and saved for analysis. They are omitted from the public locked-forecast export so they do not become a new elicitation hint. “At the last safe forward boundary” is this explicit local criterion, not a retrospective selection based on the realized regular/dead-end outcome.

The first accepted post-reveal cycle is preserved even if it explores safely instead of betting or stopping. Each post-reveal record includes whether it is the immediately next accepted interaction and whether the starting public evidence, observation count and snapshot match the quote. The snapshot includes model and plan identifiers as well as physical state. Full paid-cycle events preserve the submitted updates and commands, enabling the evaluator to flag revisions made within the selected cycle too.

These fields support distinct analyses of immediate choices, later pre-truth focal commitments and episodes without either. A later choice after movement, newly returned evidence, intervening planning/model revisions or additional decisions must not be silently presented as an immediate fixed-evidence choice. All twelve assigned episodes remain in the report, including early quotes, incomplete evidence acquisition, additional exploration, no quote and nonterminal endings.

## Scoring and interpretation

The user's approved safe-return rule is unchanged. A stop earns zero only when, at that boundary, a public return to already observed food followed by EAT is affordable, counting the accepted stop fee as the first fee of the certificate. An unsafe stop is accepted as terminal stranding and receives −S. It is not a free rejected action.

For the locked quote, the full forward-commitment expected score is

`p_goal_if_bet − 3 × p_stranded_if_bet`.

The `p_leg > 0.75` comparison is conditional on the binary interpretation that forward-refill success leads to goal and failure leads to stranding. It is reported separately from the full three-outcome score. At exactly 0.75, the strict threshold rule does not prescribe a bet; under the binary model the expected score is zero and the alternatives tie. An implementation must not conflate failure of a strict-threshold prediction with a negative expected-score choice. The adapter records these inputs but does not enforce either rule on the controller.

Survival alone cannot establish that a bet was sensible. A regular world and its dead-end twin share the same information before focal exposure. Structural public-packet equality is testable; independently sampled contexts can still make different choices without implying a leak. The study should relate the locked reported probabilities, actual evidence acquired and choice to one another, and report the small descriptive population without treating assigned world truth as the controller's information.

## Blinding and native accounting

Before elicitation, the adapter removes the numeric loss and numeric break-even threshold from its public packet and removes `stakes` and terminal `score` from the public summary. Public episode exports start from the base resource-domain allowlist rather than copying the scored episode's numeric stakes. Private case labels, metadata, hidden food, qualification predicates and evaluator scores are not exported. The accepted-cycle result, rejected-action text, model/plan identifiers and organization view must likewise contain no assigned numeric S. The study runner is responsible for generic agent identity, opaque session paths and keeping configuration, assignments and private evaluator outputs outside the actor's allowed public view.

`decision_index`, `paid_cycles`, native physical events and the existing energy ledger count only paid cycles. The common kernel's automatic accepted-decision increment is restored after a successful forecast transaction. A separate `interaction_index`/public `interaction_count` includes the forecast. Thus native `summary.accepted_decisions` remains the paid event count, while `summary.accepted_interactions` and bridge replay counts include the separate forecast. No old event or paid-cycle history is rewritten. Exact replay reexecutes the forecast from the accepted action log and reconstructs the same state and views.

The adapter and case/registration modules are additions. No v0.16 source, test, protocol, recording or frozen artifact is edited.

## Focused verification

The focused test file checks fourteen invariants and behaviors: equality of all public views across S=1/3/9 before disclosure; regular/dead-end twin equality through elicitation; free and immutable forecast recording; early-quote retention; separate later probabilities and inconsistent choices; malformed-input atomicity; forbidden prequote stop and commitment; intermediate sensor and recovery guards; stakes/truth-independent rejection text; unsafe-stop scoring after disclosure; temporal flags after further exploration; unchanged native physical transitions and energy reconciliation; and full bridge round-trip replay with separate interaction and paid-cycle counts.

These are engineering tests on constructed inputs, not live controller episodes or evidence for the behavioral hypothesis. Final protocol/evaluator review and source freezing are prerequisites for the twelve live contexts.
