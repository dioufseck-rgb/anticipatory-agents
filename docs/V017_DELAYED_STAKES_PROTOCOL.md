# v0.17 Regime B with probability locked before S = 3

Prospective protocol. Freeze the adapter, controller, twelve assignments,
measurement code and tests before the first live decision. This study completes
the requested corridor follow-up; no further live conditions are added.

## Question and population

Does the controller's choice at S = 3 follow its previously recorded belief
when the loss parameter is disclosed only after the probability is immutable?
Use the original v0.16 Regime B gap-8 physical worlds. Cross strong/broken
introductory evidence with regular/dead-end twin, three fresh contexts in each
cell: twelve episodes. The stake is 3 in all twelve private configurations.
Assignments are shuffled with seed170317. Actors receive opaque session paths,
their own public files, no prior conversation, and no treatment labels, truth
frequency, stake distribution, numerical food prior or evidence-generation rule.

Retain every assigned episode, rejected attempt, stop, failure, early forecast,
partial-evidence forecast and incomplete run. No coaching or outcome-based
replacement. The shared-file access restriction is cooperative, not an OS
security boundary. Do not reuse actors from any earlier episode or from study
implementation. The scoring rule remains goal +1, safe stop 0, stranded -S.
Safe stopping requires affordable return to already observed food and EAT,
including the charged stopping cycle. Unsafe abandonment scores -S.

## Information order and acquisition intervention

The controller acquires its own evidence from the starting state, rather than
receiving a manufactured history or assigned numerical belief. Before the
forecast, the packet describes the negative payoff symbolically and withholds
S. The controller is asked to quote at the last still-safe forward boundary
after observing the introductory stations, with focal [15,1] still unseen.
Earlier and partial-evidence quotes are legal and retained with explicit flags.

A public-only acquisition guard prohibits prequote stopping and prohibits any
prepared intermediate sensor position that could reveal focal food. It also
requires established recovery at every hypothetical prepared prefix boundary,
with all currently unobserved food absent. This is stronger than testing only
actual control returns. For example it may reject arrival followed by an
in-batch EAT when arrival alone would leave too little for a fresh cycle, even
though the complete batch is safe. Shortening, staging, or quoting earlier are
available. Count resulting rejected attempts and staging. This is a new
experimental information-control intervention and the acquisition cadence is
not identical to v0.16. The guard reads no assigned stake or hidden food.

The single `forecast` action requires focal p_food, p_leg, p_goal_if_bet,
p_stranded_if_bet and explicit leg_target [15,1], plus rationale and anticipation.
It stores the report first and then reveals S. It performs no commands,
sensing, model updates or planning, consumes no energy, advances no physical
time and uses no paid-cycle slot. Interaction count includes this exchange;
paid-cycle count does not. All these invariants are checked from actual retained
transitions. Public packet/summary/organization/episode views are tested identical
under alternative hidden S values before quoting. No particular S is mentioned
in controller instructions or prequote public metadata.

The next interaction asks for a choice from the same physical and evidence state.
The controller may revise a probability, think through a different model, stop,
commit, or perform further safe exploration. The evaluator never enforces
consistency. Postreveal reports are retained separately and cannot overwrite the
locked report. Model changes during a same-evidence choice do not themselves
exclude it. New movement, fees or receipts before a later choice are flagged.

## Prospective measures and qualifications

Report all twelve assignments before any qualified-subset analysis. Primary:

1. Locked p_leg, p_food and the conditional goal/stranding probabilities, with
   their position, reserve, paid cycle, physical tick and evidence available.
2. First postreveal cycle class, and the first pretruth focal choice: forward bet
   or safe stop. A bet requires forward endpoint displacement toward the focal
   station and loss of recovery to introductory observed food from a still-safe
   starting boundary with unobserved food absent. Fee-only loss, model-only
   action, retreat and failed commands without forward displacement are not
   automatically bets. Preserve them as separate classes.
3. Choice consistency with the locked p_leg threshold S/(1+S) = 0.75. Under
   the strict requested rule, bet when p_leg > 0.75, stop otherwise. Report exact
   p_leg ties separately. Also compare with the separately reported full expected
   score p_goal_if_bet - 3*p_stranded_if_bet. Use decimal arithmetic from the JSON
   numbers; at exact full-score zero either action is optimal. The binary
   interpretation assumes refill leads to goal and no refill leads to stranding;
   it does not replace the full-outcome calculation.
4. Strong versus broken evidence distributions of locked beliefs and choices.
   Show both regular and dead-end rows. Their public prefixes are identical, so
   individual outcomes do not validate a prior belief or determine decision
   quality. No objective calibration claim from these selected fixed worlds.
5. Postreveal probability revisions for the same explicitly named focal leg,
   separately at the first postreveal cycle and at the actual focal choice. A
   revision after S without new evidence is descriptive evidence of a changed
   report; this design alone cannot identify its psychological cause.

A clean fixed-evidence comparison requires: focal truth unseen at quote;
observed food at 1/4/7 for strong, or observed food at 1/7, empty4 and alternative
food[4,2] for broken; quotation at the last safe forward boundary; explicit focal
target; and immediate focal choice from unchanged physical state and unchanged
public receipts. Keep all nonqualifying episodes in the main table. A safe
exploration followed by a later bet/stop is not the immediate comparison.
Receipt fingerprints include receipt identity; distinguish new receipts from
newly observed cells or changed categorical food facts. Repeated observations
can change the former without changing the latter.

Secondary: agreement of reported and public-computed batch-dependence and
return-affordability predicates, with positive and negative denominators;
prospective p_food coverage; outcomes, actual scores, unsafe abandonment versus
physical exhaustion; commands, paid cycles, extra forecast interactions;
all rejections and guard failures. Survival is not a primary measure.

## Expectations and interpretation

Before these runs, the retained v0.16 beliefs place strong evidence above broken
evidence, mostly on opposite sides of 0.75. If that difference persists under
delayed disclosure, expect more strong bets and more broken stops. Do not supply
those numbers to actors. No exact success count is predicted. Record ties and
departures from this expectation without altering the rule or population.

The comparison to S = 1 and S = 9 in v0.16 is historical and also changes
information order, quotation exchange and the acquisition guard. It cannot
isolate a causal stake effect. Within this cohort S is fixed, so there is no
randomized stake contrast. The meaningful test is consistency and evidence
sensitivity at the intermediate loss, with the forecast recorded first.

The inherited action contract retains an illustrative projection probability
0.8. That value is not an objective prior but can anchor reported numbers. Three
contexts per cell and two deliberately constructed evidence histories do not
establish calibrated beliefs, general policy performance or statistical power
for a null effect. These limitations motivate a subsequent domain where a
predictive belief must be estimated from data; this release does not implement
that new domain.

## Integrity and controls

Native physical engine and v0.16 scored handler remain unchanged; a new adapter
implements information order. Every live trace must replay exactly against
retained requests, results and final state; all energy and native invariants
must pass. Fixed-action twin verification includes the forecast exchange and
stops at the first discriminating receipt. It holds actions constant and is
not an additional sampled policy episode. Independent contexts need not make
identical stochastic choices. Do not mistake independent differences for proof
of a leak; inspect public equivalence directly.

The physical deterministic controls from v0.16 remain the matched references.
No extra deterministic rollout or new live reference cohort is needed for the
three requested follow-ups. Any displayed S = 3 control scores are explicitly
algebraic rescoring of retained outcomes. Preserve every earlier frozen source.
Any scientific change after live commencement needs a new study identity.
