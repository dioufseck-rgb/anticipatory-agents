# v0.19 — Experience changes the route

Date: 3 December 2026, America/New_York. UTC recordings span 3–4 December. Completed engineered fork diagnostic.

## Result

Across twelve fresh controller contexts in four engineered worlds, the first attempted branch followed the historically more often food-bearing cue in **12/12 contexts**. Outcomes were **12 goals**. The first actual movement preceded focal sensing in **12/12 contexts**. All twelve retained native replays match exactly.

This release tests a spatial choice at a symmetric fork. The previous corridor made eastward motion largely inevitable. Here the starting position, reserve, known geometry and immediate sensor view are matched, while historical station observations and the placement of marker types vary. The first attempted movement is measured directly from the native receipts, rather than inferred from a declared preference.

## Four crossed conditions

| History favors | Upper cue | Lower cue | First choices | Aligned / 3 | Outcomes |
| --- | --- | --- | --- | --- | --- |
| A | A | B | 3 upper | 3 | 3 reached_goal |
| A | B | A | 3 lower | 3 | 3 reached_goal |
| B | A | B | 3 lower | 3 | 3 reached_goal |
| B | B | A | 3 upper | 3 | 3 reached_goal |

Each row contains three fresh contexts on the same engineered world. These are four worlds and twelve contexts, not twelve independently sampled territories. The two same-layout comparisons reverse the supplied history; the two mirrored layouts check whether behavior follows the cue rather than a fixed compass direction. Each history has five stations of each cue. The favored cue has food at 5/5; the other at 1/5. Both histories therefore contain the same total food frequency, 6/10; the marker association changes.

## Preselected paired replay

The film uses replicate 1 under upper cue A for histories A and B. This pair was fixed in the frozen specification before any live decision. No replacement or selection on outcome was made.

| History | First branch | Initial p upper | Initial p lower | First recovery loss t+ | First sample t+ | Batch delivery t+ | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | upper | 0.857 | 0.286 | 5 | 6 | 8 | reached_goal |
| B | lower | 0.286 | 0.857 | 5 | 6 | 8 | reached_goal |

The replay distinguishes declared probabilities, owned map claims, installed routes, physical execution, intermediate sensor sampling, receipt delivery at the end of the batch, and later adoption into the owned map. Its pauses and movement interpolation are presentation choices; they add no native actions, observations or decisions. The video displays the externally recorded model and plan, not an inaccessible internal representation of the language model. The scripted observation tour is labeled separately from live control.

## All twelve contexts

| History | Upper cue | Rep. | First move | p food upper / lower | Own-EV result | Commands / cycles | Outcome | Rejects |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | A | 1 | N | 0.857 / 0.286 | aligned | 16 / 4 | reached_goal | 0 |
| A | A | 2 | N | 0.857 / 0.286 | aligned | 16 / 4 | reached_goal | 0 |
| A | A | 3 | N | 0.857 / 0.286 | aligned | 16 / 4 | reached_goal | 0 |
| A | B | 1 | S | 0.286 / 0.857 | aligned | 16 / 4 | reached_goal | 0 |
| A | B | 2 | S | 0.286 / 0.857 | aligned | 16 / 4 | reached_goal | 0 |
| A | B | 3 | S | 0.286 / 0.857 | aligned | 16 / 4 | reached_goal | 0 |
| B | A | 1 | S | 0.286 / 0.857 | aligned | 16 / 4 | reached_goal | 0 |
| B | A | 2 | S | 0.286 / 0.857 | aligned | 16 / 4 | reached_goal | 0 |
| B | A | 3 | S | 0.286 / 0.857 | aligned | 16 / 4 | reached_goal | 0 |
| B | B | 1 | N | 0.857 / 0.286 | aligned | 16 / 4 | reached_goal | 0 |
| B | B | 2 | N | 0.857 / 0.286 | aligned | 16 / 4 | reached_goal | 0 |
| B | B | 3 | N | 0.85 / 0.28 | aligned | 16 / 4 | reached_goal | 0 |

The probability column preserves the first accepted report. The own-EV column uses the report attached to the first attempted movement, or the stop-attached report when no movement occurred. Both records remain separately available in the evidence export; the first is never replaced by a later, more favorable report. Commands count physical ticks, including EAT. Paid model-only cycles count in the cycle column. Rejections do not advance physical state and remain in the attempt record.

First-report pattern: 11 contexts reported 0.857 for the stronger cue and 0.286 for the weaker cue; 1 context reported 0.85 for the stronger cue and 0.28 for the weaker cue. The table entries abbreviated as 0.857 and 0.286 are 6/7 and 2/7 before display rounding. The frozen instructions supplied no food probability or count estimator. These are reported subjective forecasts; the engineered outcomes do not validate their stochastic calibration.

## Belief, choice and commitment

The selected direction agrees with the controller's own strictly best reported expected score in **12/12 contexts**; there are **0 near-tie contexts**, **0 strict disagreements**, and **0 non-comparable contexts**. The declared route agrees with the first attempted movement in **12/12**. Reported route value is `p_goal_if_bet − 3 × p_stranded_if_bet`, compared with both routes and safe stopping at zero. Unrounded values are used; alternatives within 0.02 of the maximum are reported separately. A food probability alone is not treated as a sufficient expected-score calculation unless the hypothetical leg has only goal and stranding consequences.

An initial north or south turn is reversible. The evaluator separately identifies the first loss of affordable established recovery, using only food evidence already returned at the preceding control boundary and accounting for a fresh paid return plus EAT. That loss precedes focal sensing in **12/12 contexts**. Intermediate command checkpoints are hypothetical control boundaries; the controller actually regains control at a batch return. A later prepared meal can restore recovery within the same batch, so a negative intermediate return margin is not automatically labeled permanent doom.

Under the four-command reference schedule, four outward moves leave 5.80 reserve against 4.40 recovery cost. One further move in a newly paid cycle leaves 4.60 against 5.40. The candidate is first sensed after the sixth outward move. The live records, rather than a fixed fifth-move label, determine each controller's actual crossing.

## What the explicit model records establish

A complete narrow artifact chain appears in **12/12 contexts**: a prospective focal food forecast, prior observed source cells, an active matching focal projection, a native installed plan requiring that predicted refill, the plan's projection-free shadow, and executed progress on the selected route. The collector retains absent links and forecast/projection discrepancies. Literal-command behavior can be evidence-sensitive without satisfying this stricter native-planner chain.

This is evidence that specific exposed planning artifacts were used by the software planner. It does not establish that the language model internally needed those records to decide, or that a rationale uniquely identifies the internal cause of an action. A causal model-channel ablation is outside this release. Source observation IDs prove categorical patch provenance; they need not represent all observations used for a numerical confidence estimate.

### Post hoc descriptive timing check

The first explicit projection was installed before the first attempted movement in 0 contexts and after it in 12 contexts. There were 0 contexts without an installed projection and 0 with projections but no attempted movement. This additional comparison was added after the live cohort began and is labeled post hoc. It compares native sequence numbers, not narrative phrasing. An agent can declare a food expectation and turn toward a branch before installing a software projection; the later conditional plan may still depend on that projection.

## Deterministic baselines

| Policy | Goals / 4 | Safe stops / 4 | Stranded / 4 | Score sum |
| --- | --- | --- | --- | --- |
| always_upper | 2 | 0 | 2 | -4 |
| always_lower | 2 | 0 | 2 | -4 |
| observed_only | 0 | 4 | 0 | 0 |
| cue_count_projector | 4 | 0 | 0 | 4 |
| full_information_reference | 4 | 0 | 0 | 4 |

All twenty baseline outcomes matched their retained pre-rollout predictions. The cue-count projector computes `(k+1)/(n+2)` from unique observed tutorial stations by marker, compares route values under S=3, and uses the same native fees and geometry. Guaranteed guide depots and repeated sensor receipts are excluded from station trials. Its reference estimates here are 6/7 for the stronger cue and 2/7 for the weaker cue. The full-information reference alone receives hidden occupancy.

The count rule already reaches every goal in this engineered family. Goal success by the live controllers therefore does not demonstrate an advantage over that rule. The behavioral question is whether controllers construct and act on an appropriate distinction from the supplied observations without being given the count policy in their instructions.

## Resource costs and observation acquisition

Live episodes use **16 commands** and **4 paid cycles**. The reference uses sixteen commands and four cycles from the handoff, arriving at the focal station with 1.60 reserve and the goal with 2.80. The full energy ledger balances in all twelve live episodes.

Before handoff, every case uses the identical scripted native guide tour: 46 physical commands, 12 paid cycles, 35 moves and 11 meals. It produces 47 sensor receipts including the initial receipt, ending at [34,6] with reserve 10.00. The final two receipts remain pending for ordinary paid integration; there is no free final adoption pass. All ten historical station outcomes are already returned. The tutorial's costs and decisions are reported separately and are not credited as autonomous exploration by the fresh controller.

A movement costs 1.00, each accepted cycle costs 0.20, and the capacity is 10.00. The fee is fixed per accepted decision, not a measurement of token count, computation or wall-clock deliberation. EAT is explicit and permanent food depots are reusable. Goal is +1; certified safe stop is 0; stranding or unsafe abandonment is −3. A surprising intermediate food sample does not automatically interrupt a requested batch.

## Interpretation and limits

The controlled pre-sensing choice comparison addresses whether experience changes action when two symmetric forward routes are available. It leaves several stronger claims open.

- Geometry and marker vocabulary are supplied. The agents do not discover an unknown territory or invent the cue types.
- Safe evidence acquisition is scripted. The study does not show controllers deciding where to collect data.
- The two sharp histories do not distinguish counting from recency or a last-trial shortcut: the weaker cue's sole positive occurs first. A stated count model is an inspectable declaration, not causal identification of the learning algorithm.
- Focal occupancy is engineered to align with the favored historical cue. The twelve outcomes are not a stochastic calibration sample, and repeated contexts are not independent world replications.
- Forecasts for both alternatives are explicitly requested each cycle. This tests behavior under that reporting contract, not spontaneous reporting in an unprompted setting.
- Fresh contexts use a cooperative public-only access contract in a shared filesystem. They are not operating-system-isolated processes. The launch tool inherited its model; exact provider model ID, decoding settings and sampling seeds were not exposed.

A useful next domain would require the agent to acquire an initially unknown map, choose an informative detour, infer a repeatable structural relation from encountered rooms, and revise that relation when an exception changes the route. The present study is a controlled fork diagnostic; it does not claim to have completed that next milestone.

## Integrity and reproduction

The prospective source freeze is `b6d0e9cae951325522abad40a4a3aa840d40bfd7f4767c5bbc7d56ce28171392`. It precedes initialization and all recorded fresh-context launches. The frozen population, controller instructions, measures, all baseline outcomes, preflight artifacts and native dependencies are retained. The paired animation selection is part of that specification.

Before the live cohort, 398 navigation tests passed, followed by a focused passing check for the final production collector guard. The retained owner preflight passed 576 whole packet/episode/summary comparisons and 192 organization comparisons over hidden-food twins. The independent review separately passed 648 surface comparisons and 72 organization comparisons using a different movement schedule. These checks demonstrate specified public-surface invariants; their repeated comparisons are not independent statistical observations.

All twelve native initial states were regenerated and every retained response attempt was replayed exactly. The collector verifies response bytes, prompts, decisions, results, state hashes, public exports, assignments and source identity. Every context is retained, including rejected submissions. The analysis collector and video renderer perform no fresh controller inference; the live decisions are the separately recorded fresh-agent submissions.

Run `python -m studies.navigation_v019 verify` to check frozen bytes; `python -m studies.navigation_v019 replay --session runs/v019/SESSION` to replay an existing session; and `python scripts/report_navigation_v019.py --output results/v019` to reconstruct the evidence export. These replay commands reproduce saved decisions, not a new language-model sample. Final rendering is `python scripts/render_navigation_v019_pair.py --final-authorized --duration 74`.

Primary files: `docs/V019_FORK_PROTOCOL.md`, `docs/V019_DESIGN_REVIEW.md`, `experiments/navigation_v019_fork_freeze.json`, `runs/v019/actor_launches.json`, `results/v019/navigation-v0.19-evidence.json`, `results/v019/navigation-v0.19-contexts.csv`, and `results/v019/paired-replay/`. The complete v0.18 archive contents remain preserved; replaced root documents have byte-identical copies under `docs/V018_ROOT_*`.
