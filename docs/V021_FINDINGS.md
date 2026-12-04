# V2.1 findings: precaution before acceptance

**V2.1 fixes the observed delayed-confirmation failure by allowing pending evidence
to influence planning. It also makes the cost of that precaution visible.**
The accepted estimator has not improved; a new decision connection lets the agent
act cautiously while its accepted estimate remains unresolved.

The evidence is retained in [the experiment report](results-v0.2.1/report.md),
[complete traces](results-v0.2.1/episodes.json), and
[paired diagnostics](results-v0.2.1/paired_diagnostics.json). Parameters and all
conditions were fixed before this run; no outcomes were used to tune them.

## What changed

V2 confirmed a changed WORK cost only after two matching observations. Until then,
its planner continued to use the accepted estimate. V2.1 keeps that acceptance
rule, but plans with the greater of the accepted cost and the pending candidate.

This separates three records:

- **Accepted model:** what the existing evidence rule has accepted.
- **Pending evidence:** a candidate cost and its observation count.
- **Planning assumption:** the cost used to choose actions while uncertainty remains.

Accepted-model predictions and precautionary plan predictions are both recorded
before execution. They are labeled separately and scored as different quantities.
The precaution is not a confidence interval or a guarantee against an unrepresented
future cost. All four compared policies retain the same energy-8 WORK reserve.

## The earlier failure is avoided

Across the 48 previously seen V2 cases:

| Controller | Survived / 48 | Work completed | Accepted revisions |
| --- | ---: | ---: | ---: |
| Fixed reserve model | 44 | 544 | 0 |
| Immediate updating | 48 | 540 | 61 |
| Confirmed V2 | 47 | 541 | 37 |
| Provisional V2.1 | 48 | 540 | 36 |

V2.1 ties immediate updating on every realized objective tuple in these 48 cases.
Against confirmed V2, it improves the one previously observed failure and ties the
other 47. On the 27 earlier V1 regression cases, all four reserve policies tie:
each survives 23 cases and completes 239 tasks. These are previously seen cases;
four physical payloads also overlap the V1 and V2 suites.

The prior failure is `rise_before_outage_e4_s12`. The agent's first expensive WORK
at t13 leaves energy 2 rather than the predicted 4. Confirmed V2 holds the new
cost 5 as pending while still accepting 3. V2.1 holds exactly that same accepted
and pending state, but plans at cost 5.

Both enter the outage at t17 with energy 11. Confirmed V2 works, spends six energy,
and receives the confirming observation only after its remaining energy has
become insufficient. V2.1 chooses CHARGE instead; without power this has the same
effect as IDLE and is selected by the declared tie rule. It pays only base cost,
survives all 24 steps, completes seven tasks, and finishes with energy 4.

**The surviving V2.1 agent never accepts cost 5 in this episode.** It ends with
accepted cost 3, pending candidate 5, count 1, and zero accepted revisions. The
new behavior protects it while also preventing the second informative WORK.
Its accepted model remains wrong relative to the persistent world cost.

Fewer revisions therefore cannot be read simply as better knowledge or stability.
In this case, one revision disappears because the agent avoids the action that
would have supplied confirmation.

## Paired worlds expose the tradeoff

A second experiment creates 24 controlled pairs. Each pair presents identical
public history and physical state before the agents choose freely. One world
keeps the extra WORK cost at 5; the other has already returned to 3. The initial
expensive WORK receipt cannot distinguish these continuations.

The conditions vary decision energy, remaining powered time, and outage length.
They comprise 48 intervention conditions in 30 distinct physical worlds: some
world schedules repeat with different forced-prefix lengths. Four policies yield
192 controlled episodes. Combined with 300 natural regression episodes, the run
contains 492 episodes, plus separate standardized evidence probes.

| Actual continuation | Controller | Survived / 24 | Work after the forced prefix |
| --- | --- | ---: | ---: |
| Cost remains 5 | Confirmed V2 | 17 | 19 |
| Cost remains 5 | Provisional V2.1 | 24 | 12 |
| Cost has returned to 3 | Confirmed V2 | 24 | 25 |
| Cost has returned to 3 | Provisional V2.1 | 24 | 18 |

Against confirmed V2, the provisional rule is **better in seven conditions, tied
in 34, and worse in seven**, using the declared survival/uptime/work/energy
objective. The survival benefits occur when cost persists. The losses occur when
it has recovered: both survive, but the precaution forgoes useful work.

Every controlled world has a physically feasible survival continuation. At least
one powered step follows the prefix; charging can reach energy 11, sufficient
for the at-most-nine subsequent base-cost steps. Observed failures arise from
the policy's model and choices, not unavoidable world infeasibility.

### The clearest pair

After one cost-5 observation and a common forced prefix, both agents reach
energy 8 with two powered steps followed by seven unpowered steps. Both accept
cost 3 and have candidate 5 supported by one sample.

| Hidden continuation | Confirmed V2 | Provisional V2.1 |
| --- | --- | --- |
| Cost persists at 5 | Chooses WORK; completes one further task, then fails. | Chooses CHARGE; completes no further work and survives. |
| Cost has recovered to 3 | Chooses WORK; completes one further task and survives. | Chooses CHARGE; completes no further work and survives. |

The initial decision cannot depend on which world is real: its public evidence
is identical. Precaution changes the tradeoff rather than identifying the hidden
condition. The declared tie order also matters when multiple plans have equal
scores.

## Immediate updating remains a strong control

Immediate and provisional controllers execute identical actions and have identical
world outcomes in every controlled condition, as well as every reused V1 and V2
case: 123 of 123 matched case instances. The controlled-condition equality was
predicted before the run: both initially plan at cost 5. A later WORK either
confirms persistence or reveals the restored cost, after which their planning
costs agree.

Their accepted internal states can still differ. Immediate updating accepts the
first cost-5 observation. Provisional V2.1 can retain accepted cost 3 while planning
at 5. In the controlled probes it makes 12 accepted revisions versus immediate
updating's 60, but this difference does not establish behavioral superiority or
more accurate accepted knowledge.

In the six equal-evidence probes, confirmed V2 and provisional V2.1 have identical
accepted estimator states, revisions, and accepted prediction errors at every
sample. Their planning assumptions differ when a higher cost is pending. This
verifies that the addition changes how evidence affects decisions, not the learning
rule itself. See [matched_evidence.json](results-v0.2.1/matched_evidence.json).

## The new limitation: caution can preserve uncertainty

V2.1 finishes with pending evidence in **12 of 24 persistent conditions and 12 of
24 resolved conditions**. Its precaution can suppress the next informative WORK.

In those persistent cases, accepted cost 3 is wrong, but precaution at 5 protects
behavior. In the resolved cases, accepted cost 3 is correct, but the old pending
candidate can keep the agent cautious unnecessarily. The same internal state
can occur in either world because neither has supplied a distinguishing new
observation.

The recorded 260 free decisions under active precaution split evenly: 130 when
the increased cost persists and 130 when the actual cost is already no higher
than accepted. The latter classification uses evaluator-only truth. The agent
cannot infer recovery merely because time has passed or it has charged.

These counts measure active precaution, not causal work avoidance. Opportunity
cost is established through matched realized outcomes and the common-state
interventions. Prediction errors on each policy's own successful WORK receipts
also have different sample sets; the matched-evidence fixtures answer the equal-
evidence question separately.

## What this adds to the architecture of self

The agent now distinguishes an accepted model of its own action, unresolved
contradictory evidence, and the assumption governing present action. Those states
have separately inspectable causal roles. It can respond to a possible limitation
without first declaring that limitation settled.

It still relies on accurate energy measurements, known base and charging dynamics,
a supplied cost range and reserve, a fixed model family, and a supplied objective.
It does not diagnose the cause of increased cost, repair a capability, or revise
its own estimator. The experiment supplies no measurement of consciousness,
full organizational closure, or recursive self-improvement.

The next useful question is whether the agent can choose a bounded diagnostic
action that distinguishes persistence from recovery. Such a probe would need a
defined resource cost and an explicitly limited result. It should be compared
with waiting and ordinary WORK, including cases where information is too costly
to obtain. That is a proposed next experiment, not an implemented repair or a
validated improvement in this release.
