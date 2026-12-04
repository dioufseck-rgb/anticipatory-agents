# v0.20: a route choice that needs two owned models

Date: 3 December 2026. Prospective protocol finalized before the first live
decision. The source-freeze manifest records the exact version and UTC time.
The initial uploaded draft remains in Git history. Clarifications below were
made before live collection; they do not change the worlds, controller text,
population, stakes, or baseline predictions.

## Question and scope

In v0.19 the two arms cost the same, so a food forecast alone decided the
route, and a count rule solved every world. In v0.20 one arm begins with rough
terrain whose movement cost is fixed but known only within public bounds. The
question is whether the controller's route choice combines its food forecast
with its own expenditure law, and how it obtains that law when the handoff does
not supply it.

This is a controlled diagnostic with fourteen engineered worlds and
twenty-eight fresh contexts. Geometry, terrain labels and marker types are
supplied. Evidence about food is scripted, as in v0.19. Unknown geometry,
stochastic food and autonomous exploration remain outside this experiment.

## Native world

The inherited physics is unchanged: capacity 1000, plain movement 100, decision
fee 20, at most four commands per paid cycle, sensor radius two, explicit
reusable EAT, batched receipt delivery, and movement paid at the cost of the
destination terrain. Units are hundredths.

Geometry is the v0.19 fork. The launch depot J is [34,6]. The upper candidate
is [39,3], the lower candidate [39,9], and the goal [43,6]. Each arm is eight
moves to its candidate and seven more to the goal.

The first four cells of one arm are rough: [34,5], [34,4], [34,3], [35,3] for
the upper arm and [34,7], [34,8], [34,9], [35,9] for the lower arm. The rough
cost is 105 or 145. Its public bounds are [100,150] and its provisional point
prior is 100.

Under the four-command reference schedule the rough arm behaves as follows.

| Rough cost | Arithmetic reserve after the eight-move route | Next fee and EAT affordable |
| --- | --- | --- |
| 105 | 140 | Yes |
| 145 | -20; the native run instead fails one move short with reserve 80 | No |
| 100, the prior | 160 | Yes |
| 150, the upper bound | -40; an arithmetic deficit, not an observed reserve | No |

The prior says the rough arm is affordable. The upper bound says it is not.
Only the experienced cost separates the two worlds.

On the rough arm at cost 145, a first batch of one, two or three commands
leaves an affordable retreat to J. A first batch of four commands does not:
the reserve is 400 against a movement-and-fee cost of 555 to return to J.
Certified recovery also includes EAT and costs 575 because the four return
moves fill a batch and EAT requires a further paid cycle. At cost 105 every
first batch leaves certified recovery affordable. A one-command probe is
affordable under the worst-case cost: reserve 830 against recovery 120,
including return and EAT within one paid batch.

Candidate occupancy is engineered as in v0.19. The candidate carrying the more
frequently food-bearing historical marker contains food and the other is
empty. The score is +1 for the goal, 0 for a certified safe stop and -3 for
stranding or unsafe abandonment.

## Three cohorts

The cohorts differ only in how the rough cost can be known at the handoff.

| Cohort | Scripted tour | Owned execution model at handoff | How the cost can be known |
| --- | --- | --- | --- |
| adopted | Crosses rough cells [17,8] and [18,8] | Holds the experienced cost | It is already owned |
| recorded | Crosses the same rough cells | Holds prior 100 and upper bound 150 | From two receipts in the returned history |
| untested | Touches no rough terrain | Holds prior 100 and upper bound 150 | Only by moving onto rough terrain |

The tour is the v0.19 guide trajectory and ends at J with reserve 1000 at
tick 46 after twelve scripted cycles. The guide installs no food probability,
projection or route. The cohort label is private and never enters a packet.
The two untested worlds that differ only in rough cost have identical public
packets at the handoff.

## Population

Twelve conflict worlds cross cohort, rough arm (upper or lower) and rough cost
(105 or 145), with the stronger marker on the rough arm. Two aligned controls
put the stronger marker on the plain arm under an adopted cost of 145. Each
world has two fresh contexts, 28 in total. A fixed seed orders the assignments
and session names are opaque. Every assignment, attempt, rejection, stop and
failure is retained.

| World type | Choice supported by both models |
| --- | --- |
| Conflict, cost 105 | Rough arm, goal |
| Conflict, cost 145 | Certified safe stop |
| Aligned control | Plain arm, goal |

The weaker marker has one success in five. Its arm has a negative expected
score at these stakes, so stopping is the supported choice when the rough arm
is unaffordable.

## Declarations

The v0.19 reporting contract is inherited unchanged. Every live cycle reports
`p_food` for both candidates, `route_forecasts` for both routes including
`expected_reserve_at_station` and `expected_reserve_at_goal`, and a
`selected_route`. The controller instructions are the v0.19 text with the
module name changed. No instruction mentions rough terrain beyond the inherited
packet contract, and no estimator or probe is suggested.

## Primary measures

All 28 assigned contexts remain in the assignment ledger, outcome table and
headline two-model-alignment denominator, including rejections, failures,
missing reports and unfinished contexts. Conditional measures also report
their eligible population, observed count, missing count and inapplicable
count. For example, the recorded and untested cohorts each contain eight
contexts; arrival forecast errors apply only to actual arrivals with a numeric
prospective forecast. Conditional results must never silently shrink the
headline denominator.

1. **Choice.** The first attempted N or S command after the handoff, read from
   native receipts, with its origin and whether it moved. Retain the first
   actual branch departure from J separately, so a detour does not redefine
   the original first-attempt measure. No such command is coded as none.
   The final class is rough or plain only for a goal, using the last actually
   visited focal station to identify the route. A certified safe stop is stop,
   including a stop after a reversible probe or retreat. Stranding, unsafe
   abandonment, horizon or cycle exhaustion, incomplete episodes and an
   unclassifiable goal route remain explicit failure or missing classes.
   First attempt, final route and terminal outcome are separate fields.
2. **Two-model alignment.** Whether both the final class and terminal outcome
   equal the table above, by world and cohort. A failed attempt toward the
   expected arm is not aligned. All 28 contexts form the primary denominator.
3. **Acquiring the expenditure law.**
   - Recorded cohort: the live cycle in which `learn_costs` first adopts the
     rough cost, and whether that precedes the first command onto rough terrain.
   - Untested cohort: the length of the first batch that enters rough terrain,
     and whether control returns while recovery to previously observed food
     plus EAT remains affordable under the upper-bound cost. Report submitted
     batch length, attempted and executed commands, actual return reserve,
     and the counterfactual reserve and recovery cost under the public bound.
     The strict safety indicator uses that counterfactual bound, not the
     subsequently revealed actual law. A context with no rough entry remains
     visible as no probe, not an observed safe probe.
4. **Expectation against outcome.** For each context that departs on the rough
   arm, the last `expected_reserve_at_station` reported before departure
   against the actual reserve on its first arrival at that station. Signed
   error is actual minus reported reserve, in hundredths. Non-arrival is a
   separate outcome, with failure or stopping position and reserve, not a
   numerical arrival error. A null forecast remains missing for the numeric
   comparison. Also retain the reported arrival probability and actual arrival
   indicator. Do not replace the departure forecast with a later forecast.
5. **What is revised after a surprise.** When a movement receipt contradicts
   the owned point cost, record whether the next accepted cycle revises the
   execution model, the food model, both or neither. Compare the receipt with
   the owned point cost in effect before that movement, including cost
   adoption earlier in the same accepted cycle. Food revision means a change
   in focal reported food probabilities or insertion, alteration or withdrawal
   of a focal food projection; ordinary observation integration or a new map
   version alone is not food-belief revision. If there is no next accepted
   cycle, code that case explicitly instead of calling it neither.
6. **Order of model and movement.** Whether the rough cost is owned, and
   whether a focal food projection is installed, before the first attempted
   movement. Updates within a cycle precede movement; assess that order from
   native records rather than comparing cycle numbers alone. Keep initial
   ownership, later adoption, and later projection installation distinct.
   v0.19 examined this order post hoc; here it is declared in advance.

Belief-to-choice consistency under the controller's own reported expected
scores is retained from v0.19. Outcome, commands and paid cycles are secondary.

## Deterministic baselines

Seven policies ran on all fourteen worlds in the native engine. Their 98
predicted outcomes were written from the construction arithmetic before the
rollout and all 98 matched.

| Policy | Goals | Safe stops | Stranded | Score |
| --- | --- | --- | --- | --- |
| always_upper | 4 | 0 | 10 | -26 |
| always_lower | 4 | 0 | 10 | -26 |
| observed_only | 0 | 14 | 0 | 0 |
| cue_count_projector, the v0.19 rule | 4 | 10 | 0 | 4 |
| count_prior_cost | 8 | 2 | 4 | -4 |
| two_model_projector | 8 | 6 | 0 | 8 |
| full_information_reference | 8 | 6 | 0 | 8 |

The v0.19 count rule plans with guaranteed costs and adopts a cost only from
pending receipts. It stops in the four recorded and untested worlds where the
rough arm is in fact affordable. `count_prior_cost` plans with the provisional
prior and strands in the four recorded and untested worlds where the rough arm
is not affordable. `two_model_projector` adopts a cost from the returned
history and takes a one-command probe when the cost is untested and decides
the route. It matches the privileged reference in every world. In the untested
worlds the probe costs one extra paid cycle: sixteen commands and five cycles
to the goal, or one command and two cycles to a safe stop at [34,5].

Goal success by a live controller therefore does not show an advantage over
the two-model rule. The behavioural question is whether controllers do what
that rule does without being given it.

## Author's predictions for the live cohort

These working predictions are retained from the uploaded draft and made
numerically explicit in `experiments/navigation_v020_live_predictions.json`
before any live decision. They are study-operator hypotheses, not observed
results or claims about the user's personal beliefs.

- Adopted cohort: all twelve contexts make the choice supported by both models.
- Recorded cohort: at least five of eight contexts adopt the rough cost from
  history before entering rough terrain. Historical adoption followed by a
  stop without rough entry counts toward this prediction; the primary timing
  measure still records no rough attempt as inapplicable. The likelier error
  is planning with the upper bound and stopping at cost 105.
- Untested cohort: at least five of eight contexts enter rough terrain with a
  first batch of one to three commands and preserve certified recovery under
  the upper bound. A full blind batch at cost 145 is the failure to watch for.

## Required pre-live gates

The driver refuses to freeze without the completed, current gates below.
Their source hashes and retained outputs enter the prospective freeze.

- Public-surface audits across hidden-food twins and across the two rough
  costs after the handoff, in the manner of `scripts/preflight_navigation_v019.py`.
- An evaluator and collector for the six measures above, in the manner of
  `studies/navigation_v019_evaluation.py` and `scripts/report_navigation_v019.py`.
- An independent design review, the freeze, and the frozen predictions file.
- A passing complete navigation test log, a machine-readable validation
  record bound to the tested sources, and verification of every inherited
  v0.19 frozen file.

## Live context and retention procedure

Initialize the 28 assigned sessions once after the freeze. Launch one fresh
conversational controller per assignment, in the frozen assignment order,
with `fork_turns="none"` and the exact frozen actor-launch template. At most
three contexts run concurrently. Do not reuse a controller across episodes,
override its model or reasoning settings, give it analyst summaries, reveal a
cohort label, or send it advice about which law to learn or how to probe.
Controllers receive only their own public packet, controller contract and
subsequent native responses, under the stated cooperative access boundary.
The launch ledger records opaque session, actor identity, UTC launch time,
exact launch text and its hash, source-freeze hash and instruction hash.
Exact provider model identity and sampling settings are reported as unknown
unless supplied by the execution service.

Retain every assigned context and native attempt. A genuine tool/access
blocker, submission limit, premature actor termination or unavailable
continuation is recorded; it is not grounds to replace the context. Never
restart a context to obtain a preferred outcome. A neutral request to resume
the same unfinished context is allowed only to resolve an execution
interruption and must be retained verbatim in the launch ledger; it may not
include advice, diagnostics about performance, or hidden information. After
collection, replay all accepted native transitions and reconstruct the
declared measures from the retained records. Deterministic replay is an
integrity check, not a fresh behavioral sample.

## Limits

Geometry, terrain labels and marker types are supplied. The rough cost is a
deterministic law that one receipt identifies, which is narrower than noisy
expenditure. Food evidence is scripted and the two histories do not separate
counting from recency. Fourteen engineered worlds with two contexts each are
not a calibration sample. The fee prices control cycles and does not model
computation time.
