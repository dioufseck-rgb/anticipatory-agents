# v0.19: evidence-sensitive route choice

Date: 3 December 2026. Prospective protocol; frozen before the first live decision.

## Question and scope

At the same launch junction, with the same reserve, geometry and immediate
sensor view, does different recorded food experience change the first spatial
choice before either candidate station is observed? A mirror arrangement tests
whether the choice follows a cue rather than a fixed direction.

This is a controlled diagnostic with four engineered worlds and twelve fresh
contexts. It is not a stochastic calibration sample or twelve independent
world replications. Cue types and geometry are supplied. Safe acquisition is
scripted. Autonomous exploration, cue invention, unknown geometry and general
navigation reliability are outside this experiment.

The two fixed histories also do not distinguish counting from recency or
last-trial heuristics: the weaker cue's singleton occurs first, and later
outcomes separate the cues. A correct route response is therefore evidence
of transfer from the supplied experience, not identification of a particular
learning algorithm or estimator. The count projector is one explicit reference.

## Native world

The inherited physics is retained: reserve capacity 1000, plain movement cost
100, decision fee 20, maximum four commands per paid cycle, sensor radius two,
explicit reusable EAT, and batched receipt delivery. Units are hundredths.
The launch depot J is [34,6]; the upper candidate is [39,3], the lower candidate
[39,9], and the common goal [43,6]. Each arm is eight moves to its candidate
and seven more to the goal. The two arms are symmetric in distance and cost.

Candidate occupancy is engineered: the candidate with the more frequently
food-bearing historical marker contains food; the other is empty. This is
private fixture construction, never a public safety label. Forecasts remain
controller estimates. Success and calibration must not be conflated.

The goal score is +1; a certified safe stop earns 0; stranding and unsafe
abandonment earn -3. A safe stop requires established recovery to observed food
and EAT under native fee accounting. The stake is public and fixed from the
handoff. No stake-disclosure intervention is repeated here.

No automatic frontier return is installed. An outward first turn is reversible;
the later loss of affordable established recovery is a separate event. Under
the ordinary four-command schedule, four outward moves leave reserve 580 and
return cost 440. A further move in a fresh cycle leaves 460 against recovery
cost 540. The first candidate sensor sample occurs after six outward moves.
These are reference-witness facts, not a hard-coded frontier for every policy.
Alternative fee and meal schedules receive their own native recovery assessment.

## Recorded experience and matched handoff

Ten tutorial stations occupy [x,6] for x=1,4,7,10,13,16,19,22,25,28. Their
marker sequence is A,B,A,B,B,A,B,A,A,B. In history A, all five As contain food
and the first B at [4,6] contains food; all other Bs are empty. In history B,
all five Bs contain food and only the first A at [1,6] contains food.

Both histories use the same actual native guide trajectory, starting at [1,8].
Guaranteed nonstation depots occupy [x,8] for x=1,4,...,31. The guide executes
EEE,EAT ten times, then NNEE, then E,EAT. The only guide-to-upper connection
is at x31; walls at [32,8] and [33,8] prevent a shortcut to the lower fork arm.
Native sensors sample the tutorial stations from two cells away without
occlusion, as the inherited contract specifies.

The handoff is [34,6], reserve 1000, physical tick 46, after twelve scripted
paid cycles. No food probabilities or projections are installed by the guide.
The last two sensor receipts remain pending under native update ordering;
there is no free final model-adoption pass. All ten station outcomes are already
available in the returned raw history. Live contexts receive the actual
observations, owned map and cost model, with the scripted nature disclosed.
Public depots are excluded from station counts. The guide never labels a cue
as favorable and never selects a live action.

## Factorial population

| Historical evidence | Upper marker | Lower marker | Predicted first branch, if a commitment is chosen |
| --- | --- | --- | --- |
| A: 5/5; B: 1/5 | A | B | Upper / N |
| A: 1/5; B: 5/5 | A | B | Lower / S |
| A: 5/5; B: 1/5 | B | A | Lower / S |
| A: 1/5; B: 5/5 | B | A | Upper / N |

Each row has three fresh contexts. A fixed shuffle seed orders all twelve
assignments; opaque session and actor names conceal treatment labels. Every
assignment, attempt, rejection, stop, failure and incomplete episode remains
in the cohort. There are no outcome-dependent replacements or additional
contexts. Context separation is the cooperative public-only contract, not an
operating-system isolation claim. The runner does not choose live actions.

## Prospective declarations

Every live cycle reports exactly two distinct p_food entries, one per candidate; route_forecasts for both
upper and lower alternatives; a selected_route declaration; and the inherited
scalar leg/goal/stranding probabilities. Route forecasts contain p_leg,
p_goal_if_bet, p_stranded_if_bet, expected_reserve_at_station and
expected_reserve_at_goal. Probabilities are finite in [0,1]. Goal and stranded
probabilities sum to at most one; any remainder is safe stopping. Reserve
estimates are integer hundredths or null when a future arrival is not forecast.
All reports precede that cycle's execution. No numerical belief is supplied
to the controller and no count estimator is prescribed in its instructions.

## Primary measures and denominators

1. **First movement:** the first attempted N/E/S/W command after handoff,
   including a failed attempted move. N means upper, S lower, W retreat, and
   E or other failure is other. Leading EAT and model-only cycles are retained
   but do not count as movement. Stop before movement and no movement are
   separate categories. Report all twelve contexts in the denominator.
2. **Evidence alignment:** whether that first movement chooses the row's
   more frequently food-bearing cue. Report by cell and the two matched-history
   comparisons, and show mirror consistency. A safe stop is not silently
   excluded or counted as directional alignment.
3. **Belief-to-choice consistency:** preserve both the first live report and
   the report attached to the first movement batch. Compare chosen direction
   with the controller's own upper/lower expected scores,
   p_goal_if_bet - 3*p_stranded_if_bet. Safe stop has value zero. Report ties
   within 0.02 separately; abstentions, missing reports and reversals remain
   visible. The simpler 0.75 food threshold is used only when the declared
   hypothetical route has the binary goal/stranding consequences.
4. **Before observation:** record whether the first turn and the first loss
   of affordable established recovery occur before a candidate sensor sample
   and before its delivery. Determine recovery at each command with the food
   evidence available at the preceding control boundary; pending sensor samples
   must not create an earlier controller belief.

The first N/S departure after any initial other movement, later reversals,
chosen batch lengths, and outcome are additional descriptive measures. An
initial branch preference is not called an irreversible wager.

## Explicit model mechanism

Separately report the prospective chain: historical observations, candidate
food forecasts, explicit projections, a native installed route whose EAT or
feasibility uses a prediction, and the selected commands. Record absent
projections and forecast/projection disagreement. Model-only records do not
substitute for changed behavior. A projection-free shadow diagnoses dependence
inside the native planner; it does not establish necessity of external model
records for the LLM's own reasoning. No such causal ablation is claimed.

## Baselines and predictions

Run always_upper, always_lower, observed_only, cue_count_projector and a
privileged full-information reference on each engineered world. Public
baselines receive exactly public packets. The reference alone receives hidden
occupancy. Point predictions are separately retained in
experiments/navigation_v019_baseline_predictions.json before rollout.

The count projector uses unique observed tutorial stations, (k+1)/(n+2) per
cue, and the same geometry, fees, planning and score. It is a supplied rule,
not a claim of rule discovery. Fixed upper and lower policies each predict
two goals and two strandings; observed_only predicts four safe stops; the
projector and reference each predict four goals. Expected live directions are
the four-row table above, conditional on willingness to commit. No goal-rate
or calibration superiority over the projector is predicted.

## Pre-live gates

Verify native goal witnesses, food visibility, fee/meal ordering, mirrored
recovery margins, actual tour receipts, exact handoff matching, invalid-action
atomicity, and absence of automatic helpful truncation. Check whole public
packets, model history and organization exports for hidden fixture labels.
Across unseen focal-truth twins, public views and deterministic public-policy
decisions must be identical until a differing food receipt is sampled/delivered.
Across the two evidence histories, permit only recorded historical food and
its legitimately derived map/identity information to differ at the handoff.

Freeze this protocol, controller instructions, source, evaluator, predictions,
population specification and completed preflight record before initialization
or any live decision. Verify the source freeze at every submission. Retained
response replay must reproduce each final episode exactly.

## Reporting and animation

Report twelve contexts over four engineered worlds, with raw per-context
decisions and all failures. Do not compute world-level standard errors or
claim stochastic calibration. Goal success, cost efficiency, route response to
evidence and explicit-model use are separate findings. Label any later coding
or exploratory contrast post hoc.

Preselect the paired animation as replicate 1 of histories A and B with upper
marker A. Selection is fixed regardless of outcomes. If either stops or fails,
show that outcome; do not substitute a more attractive recording. An all-twelve
table accompanies the pair. Show the owned food model, candidate forecasts,
prepared route, executed trajectory, reserve and pending/returned receipts.
Interpolate movement only for display; do not invent actions or inner reasoning.

Unknown geometry and repeated chambers are a subsequent milestone. Completing
this fork diagnostic does not imply that territory construction has been tested.
