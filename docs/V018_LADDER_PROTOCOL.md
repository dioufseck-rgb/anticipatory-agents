# v0.18 evidence ladder: prospective protocol

This protocol extends the user's 3 December 2026 plan. Operational qualifications
in V018_STUDY_PLAN.md and V018_FRONTIER_ENGINE.md form part of the frozen protocol.

## Population and worlds

Twenty-four fresh contexts: L1=5/5, L2=3/3, L3=2/2, L4=4/5, L5=2/3,
L6=3/5 station occupancy. Four per level, two regular and two dead-end twins.
Station spacing is three moves; deterministic arrangements are respectively
TTTTT, TTT, TT, TTFTT, TFT, TFTFT. The last introductory station always has food;
no pair of food-bearing introductory stations is separated by more than six
moves. Introductory empty stations remain observed data, not missing values.

Long leg: focal at last introductory depot+8, goal at focal+4, radius-2 sensor,
fee 0.20. The nonstation cell last+3 is empty. A public-state algorithm detects
the retreat frontier strictly east of the last depot; a low-reserve arrival at
the depot itself does not disclose S because eating there restores range.
First focal sensing is ordinarily last+6. The regular
and dead-end twins have the same public prefix until focal food disclosure.

S lies publicly in [1,9] before disclosure and equals 3 in every assigned
episode. Safe stop scores zero only with established recovery. Preserve every
assignment and submission. An early safe stop or missing frontier pair is not
replaced and remains in the cohort denominator.

## Recorded comparison

Record all cycle probabilities. The primary pre-disclosure report is the
submitted response whose batch first ends at the frontier and discloses S in
the returned packet. The next submitted accepted cycle is the immediate
post-disclosure report. The engine records intended and actual truncated
commands. Probability fields include both the next station and the fixed focal
station, so the focal comparison always has a defined target.

Measure pre-disclosure focal p_food by level against the ordering of the
reference (k+1)/(n+2): 6/7,4/5,3/4,5/7,3/5,4/7. These are reference forecasts,
not an objective prior imposed on live contexts. Report observed station counts
at both reports and separately identify incomplete introductory evidence.

For each context compare the immediate choice with its own pre-disclosure
p_leg: bet if above .75, safe stop if below, either at an exact tie. Report the
inclusive near-threshold band [.73,.77] separately. Retain the full expected
score p_goal_if_bet - 3*p_stranded_if_bet alongside the binary comparison.
Safe exploration, model-only action, backtracking, unsafe stop, and no paired
decision are not silently mapped to bet or safe stop. Later commitment choices
are supplementary and include intervening evidence.

Report the shift in p_leg between the two reports, grouped by immediate choice,
with exact changes in evidence, position, reserve, and remaining continuation.
A change toward the chosen side can be compatible with co-adjustment, but the
movement between reports prevents interpreting it as an isolated causal stake
effect even when food/cost information is unchanged. Report near-threshold cases
individually. Summarize all six bet shares;
the weakest level with a strict majority requires at least 3 of its 4 assigned
contexts to bet. Do not assume or manufacture a monotone switching boundary.

Outcome, commands, cycles, safe-stop certificates, and prediction resolutions
are secondary. Fixed-action alternative-S and twin-prefix checks test exposure
integrity; they are replays of recorded responses, not new live episodes.

## Predictions frozen before live decisions

1. Stronger observed success histories will tend to increase focal p_food, with
   the reference ordering as the directional comparison. Exact numerical
   equality to a succession rule is not assumed.
2. L1/L2 will have more bets than L5/L6 at the same disclosed S=3. L3 is expected
   to produce the most ambiguous threshold comparison; individual forecasts
   may place it on either side.
3. Any post-disclosure movement toward the eventual choice is expected to be
   most visible near .75, if present. A null shift is an admissible result.
4. Matched regular/dead-end public prefixes will be structurally identical when
   actions are held fixed. Fresh contexts need not choose identical actions.

Results are descriptive at four contexts per level. No historical S=1/S=9
contrast is interpreted as a causal stake effect under this changed protocol.
