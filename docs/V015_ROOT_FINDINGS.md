# v0.15 — Food models, expenditure learning, and timely control

**All four fresh live controllers reached their goals. More revealingly, the longer-gap exception exposed a narrow intervention window: the recorded one-command inspection preserved an affordable refill; extending that same prepared batch by two moves stranded the agent.** The latter result is a separately labeled deterministic replay intervention, not another live trial.

This release implements the proposed energy-constrained world, preserves v0.14, freezes its rules and baselines before live execution, and retains exact response bytes, model histories, predictions, routes, receipts and evaluator records. It provides an interactive replay of the agent's explicit food model and expenditure model. These are owned symbolic records, not a visualization of hidden neural activations.

## 1. What changed

The body has a capacity of **10 energy units**. Plain movement costs 1 unit; rough movement actually costs 1.25. Each accepted control cycle costs 0.2. A cycle can integrate evidence, revise food and expenditure models, prepare a route, and execute up to four commands. Charging the bundle avoids making survival depend on whether a model update and a plan installation happen to be separate API calls.

Food is a permanent refill depot. Eating restores the reserve to capacity, costs zero energy, and occupies one prepared command. It is not automatic on arrival. A prepared EAT can restore the body at exactly zero within an already-paid cycle. Reaching food at zero at a control boundary cannot pay for a new decision. A body can also be stranded with positive reserve when the next decision plus even its cheapest move exceeds that reserve.

The movement and eating rules apply equally to live controllers and deterministic baselines. All can install a searched route or prepare a literal batch, including a meal followed by movement. Reactive baselines therefore choose their own eating behavior; they do not quietly receive the anticipatory planner's meal schedule.

This is a staged extension. **Geometry is supplied in v0.15; hidden food and expenditure are the new unknowns.** v0.14's occupancy-discovery study remains intact. The new cases have two corridors and repeated connecting stations: 25×5 cells with 55 traversable cells for the shorter-gap family, and 31×5 cells with 67 traversable cells for the longer-gap family. These are deliberately small worlds with meaningful resource commitments, not complex natural terrain.

The first station interval is four moves. Later upper-station intervals are six or eight moves. Regular worlds place food at those stations. Exception worlds relocate one expected depot to the lower corridor. A matched extra lower depot appears in both members of each pair, so the exception has an onward feasible route. Hidden food and actual costs are absent from public packets; regular and exception members of each gap pair have identical initial public information.

The sensor reports exact food presence/absence within Manhattan radius two after each command, without occlusion. Intermediate readings are retained but become available to the controller only when its batch returns. A food prediction being refuted does not interrupt execution automatically. This makes the amount of behavior committed before looking again consequential.

Source: [frozen protocol](docs/V015_PROTOCOL.md), [implementation contract](docs/V015_IMPLEMENTATION_CONTRACT.md), [prelive review](docs/V015_PRELIVE_REVIEW.md).

## 2. Complete live population

Exactly four fresh controller contexts ran, one per declared condition. All attempts were retained. There were no rejected submissions, failed moves, restarts, or selectively discarded trajectories.

| Case | Goal | Physical commands | Moves | Meals | Paid cycles | Final energy | Food forecasts later correct |
|---|---:|---:|---:|---:|---:|---:|---:|
| Six-step gaps, regular | Yes | 27 | 24 | 3 | 8 | 1.60 | 3 / 3 |
| Six-step gaps, exception | Yes | 27 | 24 | 3 | 8 | 1.60 | 2 / 3 |
| Eight-step gaps, regular | Yes | 34 | 30 | 4 | 11 | 7.80 | 3 / 3 |
| Eight-step gaps, exception | Yes | 34 | 30 | 4 | 10 | 5.80 | 2 / 4 |

The controllers made **37 accepted decisions**, captured **5 observed patterns**, and proposed **13 projected instances**. All 13 claims were prospective food-presence claims and all were eventually tested by actual local observation: 10 correct, 3 false, none untested. First-per-cell and all-instance populations coincide in these runs. These counts are descriptive; the cells and episodes do not constitute independent calibration trials.

The four trajectories used 108 movements and 14 meals, for 122 physical commands. They consumed 114.50 units in movement and 7.40 in decision fees, received 98.70 in refill gains, and retained 16.80 in total final reserve. Starting reserve was 40 units across the four bodies. Every native energy ledger reconciles exactly.

All four complete recordings reproduce exactly from retained response bytes. The evaluator's public invariant checks and private receipt-truth checks pass for every episode. The source freeze matches the code used to initialize and step the population.

Source: [complete evidence](results/v015/navigation-v0.15-evidence.json), [study manifest](runs/v015/study.json), and each session's public episode/private evaluation under runs/v015.

## 3. What was actually constructed through experience

Every controller first encountered food at the initial two station locations. It then captured a one-cell observed depot pattern and projected food at later station anchors. Source receipt IDs, source coordinates, target coordinates, confidence, model version, plan version and creation order were retained. No recurrence rule was supplied to the controller. Choosing the analogy and its targets was a controller decision; copying the selected source value and checking it against later receipts were native mechanics.

The construction here is modest: **an experienced depot at a repeated landmark motivates a translated resource claim**. The controller did not learn a multiscale grammar, infer a fractal geometry, or construct a hierarchy of territories. The known repeated geometry gives the resource analogy a scaffold. That limits the result while making the source of a survival forecast inspectable.

In five searched-plan installations across the population, removing projected food from the identical model state, reserve, target and policy changed the route and its reachability. In the longer-gap exception, two plans were affected: the initial upper-station forecast and a later lower-corridor forecast. This establishes that explicit food predictions entered preparation. A shadow route is not a separate controlled episode, so these differences do not measure the causal survival benefit of projection.

Current reserve was exact throughout. The learned self component was the expenditure law. The supplied rough-cost point prior was 1.00 and its guaranteed upper bound was 1.50. All controllers experienced two rough moves costing 1.25, then explicitly adopted 1.25 for that class. There were eight underestimated rough moves across the four initial batches, each underestimated by 0.25. The other four initial plain-movement predictions were exact. **All 96 movement predictions after adoption were exact**, including 18 further rough moves.

That rapid learning depends on the public promise that a terrain class has one fixed cost. One receipt can identify such a law; it would not identify a noisy or drifting expenditure process. The native records preserve both the original provisional model and the adopted model, rather than rewriting the earlier predictions.

The replay also preserves the distinction between returned evidence and an integrated owned model. For example, a final sensor receipt may confirm a projected cell even though the goal terminates the episode before the controller spends another cycle to adopt it. In the shorter-gap regular run the final owned model still has one predicted-food cell, although raw observation has already confirmed it. This is a visible adoption boundary, not an untested forecast.

Source: model histories, dispatch forecasts, shadow plans and forecast records in [the evidence file](results/v015/navigation-v0.15-evidence.json).

## 4. The consequential exception

The longer-gap exception is the most informative individual trace. The controller projected food at upper stations [13,1], [21,1] and [29,1]. Food at [13,1] was confirmed. After departing that depot, the controller approached the next predicted food location under the same prepared route.

At tick 19 it was at [18,1] with **4.30 energy**. It chose a **one-command batch**. Paying 0.20 and moving east cost 1.20 in total, leaving it at [19,1] with **3.10 energy** at tick 20. The sensor then disclosed two relevant facts together: the predicted depot at [21,1] was empty, and an actual depot existed at [19,3].

The newly observed refill was two plain moves away. A fresh control cycle, those moves and a prepared EAT required **2.20 units**, leaving a certified margin of **0.90**. The controller integrated the observations, withdrew its remaining unverified upper-station projections, and replaced the route before executing its incorrect planned meal. Earlier in this long leg, returning to the previous depot had already become unaffordable; the newly disclosed lower depot provided the actionable rescue. The prior crossing was therefore still a bet on unverified food, not a guaranteed-safe trip.

The controller then constructed another hypothesis. It captured the lower depot at [19,3] and projected a translated depot at [27,3], assigning confidence 0.60. That enabled a conditional continuation toward the goal. Before reaching that supposed meal, the sensor disclosed real food at [25,3]. The controller adopted the observed depot, withdrew the still-untested [27,3] projection, and installed an observed-only plan.

At tick 29, a later receipt showed that **[27,3] was empty**. The withdrawn prediction remained in the historical denominator and was scored as false. The controller was already using [25,3], so that error no longer governed its meal. The terminal receipt also confirmed [29,1], whose earlier projection had been withdrawn after the first exception. Withdrawal therefore erased neither a later failure nor a later success.

This separates three properties that survival alone would blur: making a useful but fallible prediction, recognizing when evidence changes its operational status, and retiring a dependence before the error becomes fatal. Two of this controller's four food predictions were wrong; it still completed the mission without attempting a nonexistent meal.

Source: gap8_exception recording; forecast-001 and forecast-003; decisions 5, 6, 8 and 9, indexed from zero; [postrun review](docs/V015_POSTRUN_REVIEW.md).

## 5. A separate replay intervention: how late is too late?

After the live population finished, an independent postrun probe reconstructed the exact prefix before the critical tick-19 decision. It held the world, body, models, route, evidence, packet binding, and prior decisions fixed. It changed only the requested execution count from one to two, three or four commands. No new LLM decisions or adaptive continuation were generated. The original one-command branch reproduced its recorded post-state digest exactly.

| Prepared commands executed before return | Returned state | Reserve | Least-cost established recovery | Margin | Native outcome at return |
|---|---|---:|---:|---:|---|
| 1 — recorded decision | [19,1], tick 20 | 3.10 | 2.20 | +0.90 | Active, refill reachable |
| 2 — one extra move | [20,1], tick 21 | 2.10 | 3.20 | −1.10 | Active, established recovery lost |
| 3 — two extra moves | [21,1], tick 22 | 1.10 | 4.40 | −3.30 | Stranded |
| 4 — plus planned EAT | [21,1], tick 23 | 1.10 | 4.40 | −3.30 | Stranded; no food to eat |

In every branch, the sensor first disclosed the same missing and alternative food at tick 20, with the same 3.10 reserve. What differed was the time at which those receipts became available for control. With two or more requested commands, the controller continued its old route after the useful information already existed inside the batch.

The two-command variant is carefully distinguished from an immediately terminal state: it still has energy to make some movement, but no established refill/goal route fits its reserve. The three-command variant is immediately stranded under native physics because 1.10 cannot pay the next 0.20 fee plus the cheapest 1.00 move. The four-command variant also tries its prepared meal at the empty station.

This is a causal intervention on **local batch length in this fixed recorded state**. It shows that late control can be fatal in the implemented world. It does not show that explicit patch projection caused the successful batch choice, that the controller is generally calibrated, or that an LLM population outperforms another policy. This analysis was chosen after observing the trace and is labeled post hoc.

Source: [reproducible probe](scripts/probe_navigation_v015_batch.py), [counterfactual records](results/v015/navigation-v0.15-batch-counterfactual.json).

## 6. Baselines: resource constraints do not automatically prove anticipation

The broader comparison contains **144 deterministic ladder rollouts**: 16 worlds, from gaps 3–10 in regular/exception pairs, crossed with nine frozen policies. A further **36 on-path controls** compare three policies over spacings 1–12. These policies execute in the same native engine, with the same movement, decision, eating, sensor and batch rules. Public policies receive only their own public packets. The full-information reference alone uses private food and cost truth to select its commands.

| Deterministic policy | Goals / 16 ladder worlds | What it tests |
|---|---:|---|
| Reserve threshold 2 | 2 | Replenish only when the observed reserve crosses the threshold |
| Reserve threshold 3 | 2 | Same rule with a different threshold |
| Reserve threshold 4 | 2 | Same rule with a different threshold |
| Reserve threshold 5 | 2 | Same rule with a different threshold |
| Reserve threshold 6 | 5 | Earlier replenishment, still held during a blind batch |
| Opportunistic, one command per cycle | 10 | Frequent sensing and eating at disclosed food, with frequent fees |
| Opportunistic, four commands per cycle | 8 | Lower decision expenditure but longer blind commitments |
| Observed-resource planner | 8 | Energy forecasts using confirmed resources and bounded exploration |
| Full-information reference | 14 | Feasible native route witnesses with private resource knowledge |

The observed-resource planner intentionally stopped in its other eight worlds. Those are not goal completions; they are distinct from being stranded. The reference supplied complete witnesses for both layouts at gaps 3–9. Its failures at gap 10 are reported as absence of a witness under that declared reference policy, not as a universal proof of physical impossibility over every legal control schedule.

On the four exact live fixtures, the one-command opportunistic policy reached both shorter-gap goals but neither longer-gap goal. Four-command opportunistic control reached only the shorter regular case. The observed-resource planner reached both shorter cases and stopped in both longer ones. Threshold 6 reached the shorter regular and longer exception cases, demonstrating that outcomes can be nonmonotone with respect to apparently simpler conditions. The full-information reference and each live controller reached all four. The live sample is only one run per condition, so this is a descriptive comparison rather than an estimate of comparative reliability.

The live controllers matched the reference's **physical command counts** on each case: 27 for shorter gaps and 34 for longer gaps. They used more paid control cycles: 8 versus 7 in the shorter cases, 11 versus 9 in the longer regular case, and 10 versus 9 in the longer exception. Their extra opportunities to inspect evidence had a recorded energy price. The reference minimizes commands under its assumptions and deterministic tie rule; it is not claimed to optimize all energy or all possible cadence choices.

The free-decision on-path control is essential. With unit movement cost and food directly on the route, one-command opportunistic eating and the reference both reached the goal for spacings **1 through 10** and both failed at **11 and 12**. Forecasting unseen food cannot improve the physical ten-unit leg bound there. A poor low-threshold rule would exaggerate the value of anticipation if used as the only comparison.

The main sweep's horizontal parameter is a nominal station gap, not a universal dimensionless law. A typical upper leg also incurs an extra 0.50 rough-terrain cost and decision fees; alternate depot locations and sensor lead time matter. The frozen curve describes this family and these policies. A held-out set with broken landmark–food correspondence, matched feasibility and more live repetitions is still needed to estimate the broader value of learned food anticipation.

Source: [frozen baseline implementation](studies/navigation_v015_baselines.py), [all sweep rows](results/v015/navigation-v0.15-baselines.json), [baseline figure](results/v015/navigation-v0.15-baselines.png).

## 7. Interpretation and limitations

The supported mechanism is specific: an agent constructs a future resource claim from experience, combines it with a forecast of its own expenditure, prepares behavior that depends on those claims, and changes preparation when returned evidence makes that necessary. The energy bound turns some delays into irreversible loss. The live traces show this process operating successfully, and the local batch intervention demonstrates a concrete failure when control returns too late.

Several stronger claims remain open. The study does not establish reliable probability calibration from confidence values such as 0.75 or 0.60. The successful longer-gap crossing was still undertaken without a guaranteed return; survival cannot retroactively justify its numerical confidence. The study does not isolate every source of anticipation inside an LLM. Even with explicit projections disabled, a controller could anticipate through waypoints, batch sizes or literal commands. The explicit shadow comparison therefore isolates one model channel, not all predictive cognition.

The self model is a learned deterministic terrain-cost law together with exact reserve, rather than a broad physiological model. Food stock never depletes. Geometry and localization are reliable. Sensors are unoccluded. Patterns are single-cell translations at repeated landmarks. These assumptions make causal records clear but limit ecological complexity and generality.

The 0.20 fee is a cost per meaningful control cycle, not a measurement of how much computation happened inside that cycle. Provider latency does not advance simulated metabolism. Thus v0.15 tests control affordability and intervention deadlines; it does not directly test a model literally running faster than an advancing world. A future timing study would need an explicit world clock and computation/delay model.

The relation to predictive regulation is conceptual. Sterling's allostasis account emphasizes preparing for anticipated needs; Rosen's anticipatory-system framing concerns present control informed by an internal predictive model. The present software experiment realizes a narrow operational instance of those ideas. Four artificial navigation trajectories neither validate a physiological theory nor settle the broader theory of anticipatory systems. Background sources: [Sterling 2012](https://pubmed.ncbi.nlm.nih.gov/21684297/) and [Rosen 1978](https://doi.org/10.1016/S0140-1750(78)80003-7).

## 8. Verification and reproduction

Before live initialization, **218 navigation tests passed**, including preserved behavior, native resource boundaries, planner checks against an independent exhaustive search on 45 seeded fixtures, evidence ordering, private-data isolation, baseline fairness, evaluator purity and exact bridge replay with a rejection. All 4,628 retained v0.14 files outside the four release-root metadata replacements matched the prior release byte for byte. The replaced metadata originals remain in docs/V014_*.

The prospective source freeze is `5c3f696c39a6c7e871e7d28d972fe4138e7eff6ba3e6d3ea4703ebe802d62ee4`. Postrun presentation/probe scripts are explicitly separate from that freeze. The final release inventory and extracted-package verification are recorded in [VALIDATION.json](VALIDATION.json) and [MANIFEST.json](MANIFEST.json).

The interactive replay has 41 recorded control states across four episodes and provides a separate hidden-truth comparison. Its JavaScript, state binding and geometry were checked over 246 combinations of frame, truth layer and container width; those checks are not a browser-rendering screenshot test. All three scientific figures were visually inspected. The standalone report includes the findings, replay, figures and complete result tables. The source archive retains the raw live recordings and scripts needed to regenerate them.

Start with [README-v0.15.md](README-v0.15.md) for verification commands and file locations. Replaying retained responses performs deterministic reconstruction; it does not regenerate new LLM choices.
