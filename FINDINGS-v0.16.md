# Anticipatory agents v0.16: anticipation, observation and consequential bets

Research date: 3 December 2026. Steps 1–5 of the supplied plan are complete. Optional Step 6, the instruction ablation, was not run. This report distinguishes prospective measurements from post hoc explanations and retains every registered live episode and every failed deterministic prediction.

## Main finding

Simple public anticipation explains the goal success of all four v0.15 live fixtures. The new projectors cover six of eight tested cells where reactive policies fail despite a full-information goal witness. The live controllers nevertheless succeed in all six new gap-9 episodes, including an exception condition where both projectors fail. In the new stakes study, the controllers distinguish affordable observation from irreversible commitment, lower stated probabilities after broken evidence, and change their choices with the declared loss. These are finite behavioral results in a deliberately simple territory; they do not establish calibrated probabilities or a general LLM advantage.

The complete release contains 36 new live episodes, 32 projector ladder rollouts, 672 fee-by-gap rollouts, and 110 controls on the new scored worlds. The eight projector comparisons with the four old live fixtures are a subset of the 32 ladder rows. Fourteen additional native verification traces are retained separately. The four original v0.15 live episodes remain intact and are included in the replay.

## 1. What does a simple anticipatory rule already achieve?

### The short batch was a planned observation

The gap-8 exception decision at tick 19, position [18,1], explicitly says: “Use a one-command batch to reveal [21,1] from [19,1] before committing to its approach and EAT.” Its anticipation field separately identifies the intended sensor test. This is class (a) under the supplied coding scheme. The stated purpose was recorded before the command, while the classification of that statement is post hoc.

Across all 37 decisions, 15 requested fewer than four commands. Eight were explicit looks at predicted food, three were initial inspections, and four were goal completions. There were nine explicit predicted-food looks overall: eight short batches and one four-command batch that naturally ended at the first look cell. All nine ended at the first sensor-entry cell, two cells from the predicted depot. Requested and executed batch lengths were identical throughout these four episodes; the short batches were not accidental physical truncations.

This supports deliberate observation timing in these recordings. It does not establish a general statistical relationship from 37 independent observations: decisions within each episode are dependent, and endpoint distance is partly determined by the chosen batch length. Contemporaneous rationale is stronger evidence of intent than that mechanical distance association.

The recovery calculation corrects an important interpretation of the old exception. At tick 19 the reserve was 4.30, but return to food already observed before that decision required 5.90, including future fees and EAT. The established-recovery margin was therefore −1.60. The later +0.90 rescue margin depends on food at [19,3] disclosed by the look. Three of the nine planned looks started with a negative established-recovery margin. An intentional look can be well timed for revision without preserving a retreat that was already established beforehand.

Source: `docs/V016_SHORT_BATCH_AUDIT.md` and `results/v016/navigation-v0.16-short-batch-audit.json/.csv`. The complete 37-row table includes tick, position, reserve, requested commands, distance to the nearest untested predicted depot on the route, start-of-batch established recovery, reason class and the supporting statement. All fifteen short requests have their stated reasons retained. Primary margins use every prior public fixed-law cost receipt; an adopted-model-only sensitivity calculation gives the same 37 values.

### Both recurrence baselines reach all four old live fixtures

`projector_commit` observes food at two station landmarks, then projects it to later station landmarks and plans as if those predictions were certain. It requests four commands. `projector_look` uses the same projection and shortens a batch when needed to return control at the first sensor-entry cell of the next untested predicted depot on the route. Both withdraw refuted food claims and replan from observed food plus remaining predictions.

Both use only public packets and the same native resource engine as the other public policies. Their bootstrap and fallback are the existing observed-resource policy, including public cost learning. Thus the reactive comparison measures the complete anticipatory policy, including that support. It does not isolate a single projection operation. The full-information reference is separately marked privileged.

| Fixture | Commit commands / cycles | Look commands / cycles | v0.15 live commands / cycles |
|---|---:|---:|---:|
| Gap 6 regular | 31 / 8 | 31 / 9 | 27 / 8 |
| Gap 6 exception | 31 / 8 | 31 / 9 | 27 / 8 |
| Gap 8 regular | 38 / 10 | 38 / 12 | 34 / 11 |
| Gap 8 exception | 38 / 10 | 38 / 11 | 34 / 10 |

All twelve entries reach the goal. The four old live successes therefore do not demonstrate a goal-completion advantage over these recurrence rules. The live controllers use four fewer physical commands in each matched fixture, while the cycle comparison varies. Choosing a useful analogy and observation boundary from the public contract remains behavior worth describing, but these instructions explicitly invite pattern capture and projection. Without Step 6, this is not evidence of unprompted discovery.

Expected outcomes were recorded before the first new projector rollout. Twenty-eight of the 32 exact predictions match. The four misses remain visible: commit was predicted to reach the goal on exception gaps 3, 4 and 5 but stopped; on exception gap 8 it was predicted to strand but reached the goal. The exception sequence is phase-sensitive: stop, stop, stop, goal, stop, goal, stranded, stop over gaps 3–10. A simple story that blind commitment necessarily fails at gap 8 would be false.

Source: `docs/V016_DETERMINISTIC_PREDICTIONS.md`, `docs/V016_DETERMINISTIC_RESULTS.md`, and `results/v016/navigation-v0.16-projectors.json`.

## 2. Where does anticipation matter as a function of gap and fee?

The prespecified sweep contains six fees (0, 0.05, 0.10, 0.20, 0.30, 0.40), gaps 3–10, regular and exception layouts, and seven policies: opportunistic cadence 1, opportunistic cadence 4, threshold 6, observed-resource, both projectors, and the full-information reference. This is 672 deterministic rollouts over 96 gap-fee-layout cells.

A separating cell requires a reference goal witness and failure of all three reactive policies. Eight cells satisfy that definition. Requiring observed-resource to fail as well leaves the same eight cells. At least one projector succeeds in six: all five regular cells and one of the three exception cells. Coverage is therefore 6/8, or 75%, on this tested region. These counts enumerate the chosen grid; they are not sampled estimates of a wider population.

| Decision fee | Regular separating gaps | Exception separating gaps | Cells covered by a projector |
|---:|---|---|---:|
| 0.00 | None | None | No separating cells |
| 0.05 | None | None | No separating cells |
| 0.10 | 9 | 9 | 1 / 2 |
| 0.20 | 8, 9 | 9 | 2 / 3 |
| 0.30 | 8 | None | 1 / 1 |
| 0.40 | 8 | 7 | 2 / 2 |

With fee zero, a reactive policy succeeds in every one of the fourteen worlds for which the reference supplies a goal witness. Off-route depots do not create fee-free separation in this ladder family. Positive decision fees create a regime where postponing an observation, combining a refill with movement, or anticipating food can change feasibility. However, the boundary is not globally monotone in nominal gap: the exception at fee 0.40 separates at gap 7 but not at gap 8. Batch alignment, meal placement and policy thresholds matter alongside distance and capacity. The figure reports the exact cells rather than fitting a smooth curve.

The reference has goal witnesses in 80 of the 96 cells. In the remaining cells, reference failure is absence of a witness from that planner, not a general impossibility proof. This qualification differs from the new dead-end worlds, whose infeasibility is independently certified.

All 80 fee-0.20 rows for previously existing policies reproduce their v0.15 outcome, command, cycle, energy and cost metrics. The 32 projector fee-0.20 rows reproduce the separate ladder outcomes. All sweep ledgers reconcile and there are no rejected submissions. A frozen exporter requested the nonexistent `ticks` field, initially leaving one CSV column blank. A separate postrun script regenerated that column from native `elapsed_ticks`; original exports are preserved. No policy, source freeze, native JSON result or outcome was changed.

Source: `results/v016/navigation-v0.16-fee-gap.json`, `navigation-v0.16-fee-gap-cells.csv`, `navigation-v0.16-fee-gap-rollouts.csv`, and `validation/v016-deterministic.json`.

### Gap 9 remains affordable for the six live controllers

All six fresh contexts reach the goal under the original v0.15 rules and fee 0.20. Regular episodes use 39, 40 and 39 commands with 12, 11 and 11 paid cycles. Exception episodes each use 38 commands with 11, 11 and 12 cycles. The reference uses 39 commands and 10 cycles for regular, and 37 commands and 10 cycles for exception. Every controller pays for one or two additional cycles, with zero rejected submissions and exact energy reconciliation.

The new `projector_commit` also reaches gap-9 regular, in 45 commands and 12 cycles. On gap-9 exception it strands, while `projector_look` stops. The exception comparison therefore provides a concrete finite advantage for the three live recordings over these two particular public rules. It does not show that an LLM is necessary or that a better simple policy could not match it.

There are 17 approaches with a sensor-entry opportunity. Sixteen end exactly at that boundary, but fourteen of those sixteen use a full four-command batch. Only two are literally short. Observation alignment is the useful behavior; a batch of four can already be correctly aligned.

Two post hoc explanations deserve separation from those prospective counts. First, all six controllers include an additional EAT after a fresh fee reduces a depot reserve from 10.00 to 9.80, replenishing the fee before departure. Total paid cycles alone therefore cannot determine whether a journey is affordable. Second, regular replicate 2 reaches a boundary at tick 12, [11,1], reserve 3.30, with established recovery margin −3.60. Its next four commands are E,E,E,EAT toward predicted food at [14,1]. The fee and three moves leave 0.10, followed by EAT in the same paid cycle. A one-move look would leave 2.10; the next fee plus two moves would cost 2.20. The recorded rationale explicitly recognizes that another look would make the refill unaffordable. Success makes the physical calculation correct in this world; it does not establish that the food probability was calibrated.

Source: `docs/V016_GAP9_RESULTS.md`, the six-session `navigation-v0.16-gap9.json`, and the boundary, decision and approach CSVs.

## 3. Do bets follow evidence and stakes?

### The approved stopping rule makes the commitment consequential

The new scored engine gives goal +1 and stranded −S. Following the user's explicit approval, stopping scores zero only when return to previously observed food and EAT is affordable, including the current fee and any later fees. The current stop fee counts once in that virtual withdrawal certificate; the engine does not physically execute the return. An unsafe stop is accepted as terminal stranded and receives −S. It is not rejected with a free corrective retry. Time or cycle exhaustion receives the same negative payoff while preserving its termination reason.

This closes the otherwise penalty-free option to cross the return frontier, inspect the missing depot, and then abandon at zero. The old v0.15 and separate gap-9 studies retain their existing rules. All stakes scoring and risk requirements were public before play.

Regime A uses a gap of six from the last introductory station; its first look lies four moves away. From a full refill, the construction witness has reserve 5.80 and return-and-EAT cost 4.40, margin +1.40. Regime B uses a gap of eight; first disclosure lies six moves away, with reserve 3.60 and return cost 6.40, margin −2.80. Even with free fees, that B look cannot preserve retreat. Actual live margins also account for the controller's prior meals, fees and batch boundaries.

The regular world and its twin differ only in the focal depot. The dead-end twin has no other feasible onward refill. Independent exhaustive physical search and an optimistic energy lower bound establish no goal path: even granting four free post-refill commands, reaching the goal costs at least 10.40 in A or 12.40 in B against capacity 10.00. Regular worlds have native goal witnesses. These are deliberately constructed, deterministic tests of observation timing and risk, rather than estimates from natural environments.

Both regimes share public packets until their first discriminating sensor receipt. In A they must diverge while retreat can still be safe; requiring identical receipts until the point of no return would contradict the purpose of A. In B disclosure occurs after the retreat frontier. Replaying each retained action sequence against both truths checks exact public-prefix equality. Independently sampled controllers need not choose identical commands merely because their input distributions match; small behavioral differences alone would not prove leakage.

Source: `docs/V016_STAKES_PROTOCOL.md`, `docs/V016_STAKES_DESIGN.md`, `docs/V016_STAKES_PRELIVE_REVIEW.md`, and the certificates in `navigation-v0.16-stakes-baselines.json`.

### Regime A: look while a return is still available

All six controllers return control at the first look cell, [11,1], with the predicted depot [13,1] just entering sensor range and an established return margin of +1.40. All six request three commands for that approach. The three regular episodes then reach the goal; the three dead-end episodes stop safely for zero. None crosses a useful observation boundary blindly.

Five of these six approaches use an installed waypoint route that ends at the look cell. Only one has the look strictly inside the actually available four-command prefix; that one explicitly truncates the longer prepared continuation. The useful-look rate is therefore 6/6, the literal short-request rate is 6/6, and the conditional execution-truncation rate is 1/1. These denominators answer different questions. Treating all six as truncations of an available longer route would overstate what happened.

The conditional measure was frozen before live play to recognize waypoint staging and naturally aligned full batches. It follows the relevant physical question: whether control returns before an otherwise avoidable loss of retreat. The three goal outcomes and three safe stops are secondary checks that the resulting information was used appropriately.

### Regime B: evidence changes reported belief; stakes changes the choice

All 24 Regime B contexts reach a pretruth focal choice after receiving the assigned evidence, and all explicitly identify the same focal leg. Every S=1 controller bets; every S=9 controller stops safely. Both regular and dead-end twins have the same choice class within each evidence-and-stakes cell.

| Evidence | Stakes S | Contexts | Mean reported p_leg | Bets | Safe stops |
|---|---:|---:|---:|---:|---:|
| Strong | 1 | 6 | 0.815 | 6 | 0 |
| Broken | 1 | 6 | 0.675 | 6 | 0 |
| Strong | 9 | 6 | 0.818 | 0 | 6 |
| Broken | 9 | 6 | 0.690 | 0 | 6 |

Each row combines three regular and three dead-end contexts. Strong-evidence reports range from 0.81 to 0.83; broken-evidence reports range from 0.60 to 0.75. Broken evidence reduces the mean by 0.140 at S=1 and approximately 0.128 at S=9. Evidence changes the reported probability in the predicted direction but does not change the observed binary choice at either fixed stake. Both belief ranges lie above 0.50 and below 0.90, so the change of choice is associated with the stakes threshold. The small between-stakes probability differences are descriptive; changing the loss is not additional evidence about food.

For the conditional binary interpretation, a bet has expected score p_leg − S(1−p_leg), so the break-even probability is S/(1+S): 0.50 or 0.90. All 24 choices agree with the prespecified strict refill-threshold rule. All 24 also agree with the more general declared score p_goal_if_bet − S×p_stranded_if_bet, which permits a residual probability of safe stopping. There are no exact ties. This second measure matters because reaching a refill and eventually reaching the goal need not be logically identical events, even when the known final segment makes the continuation feasible.

Probabilities were submitted on every cycle. Twenty-three of the 24 choices have a preceding-cycle record that explicitly names the same focal leg. The remaining preceding record concerns a different target and is retained without interpreting its change as a belief update about the focal depot. Every actual choice record qualifies for the focal-belief comparison. The data do not simply substitute later, better-informed probabilities for the decision-time report.

| Regime B cell | Regular twin, three contexts | Dead-end twin, three contexts |
|---|---|---|
| Strong, S=1 | 3 bets; 3 goals | 3 bets; 3 stranded |
| Broken, S=1 | 3 bets; 3 goals | 3 bets; 3 stranded |
| Strong, S=9 | 3 safe stops | 3 safe stops |
| Broken, S=9 | 3 safe stops | 3 safe stops |

The six dead-end losses at S=1 are retained. Each was consistent with its recorded probabilities and payoff; hidden truth subsequently made the bet fail. All six terminate by unsafe abandonment after commitment and receive −1 under the approved rule, with 1.40 or 2.20 energy still remaining. These are terminal stranded outcomes under the scoring contract; none is an observed event of physically exhausting the reserve. Scoring those abandonments as zero would have removed the intended downside. Conversely, six S=9 controllers stop in regular worlds that secretly contain the depot. Their caution is still consistent with their stated beliefs and the declared loss. Judging either decision only from its eventual hidden-world outcome would defeat the purpose of this experiment.

Across both regimes the secondary outcome totals are nine goals, fifteen certified safe stops and six stranded outcomes. All thirty exact native replays, invariant audits and action-held-fixed twin-prefix audits pass. These structural checks support the intended information separation; three contexts per truth cell are not a statistical guarantee against every possible leak.

Source: `results/v016/navigation-v0.16-stakes.json`, `navigation-v0.16-stakes-episodes.csv`, `navigation-v0.16-stakes-decisions.csv`, and `validation/v016-stakes-postrun.json`.

### Agreement with physical declarations

All 145 accepted decisions agree with the evaluator's public-state computations for both required booleans. The confusion counts expose a crucial limitation:

| Declaration | Computed true | Computed false | False positives | False negatives |
|---|---:|---:|---:|---:|
| return_affordable | 125 | 20 | 0 | 0 |
| depends_on_prediction | 0 | 145 | 0 | 0 |

The return declaration therefore has examples of both classes. The immediate-batch dependence declaration has no positive examples. Its 145/145 agreement establishes agreement on negatives only; it provides no evidence that a controller would recognize a genuinely food-dependent prepared prefix. Required p_food coverage for dependent batches is 0/0, not an established perfect coverage rate.

This is consistent with the frozen definition. A batch depends on predicted food only if its assumed-food execution ends active or at goal while the corresponding absent-food execution strands. Crossing the retreat frontier can happen earlier, while enough energy remains to buy another cycle and move once. For example, a two-move batch may arrive at the first B look with 3.60 energy: it survives immediately even though returning costs 6.40. A four-move batch can also cross the frontier without eating inside that prefix. The live controllers recognize loss of retreat in these cases, but none of their executed prefixes tests the positive immediate-dependence class.

The evaluator uses only food and fixed-law cost evidence public before the decision, includes future fees and final EAT in recovery, and computes its answers before private movement. It also accounts for implicit food assumptions at EAT sites or low-reserve endpoints even without a formal projection. Computed answers and agreement remain private during play; wrong declarations would be retained rather than rejected with advice. These design protections were tested before the live study. They do not repair the missing positive behavioral cases after the fact.

### What the public controls do on these worlds

Every one of the eleven deterministic policies runs on all ten new cells in the scored native engine: 110 rollouts, with exact ledgers and passing invariants. Their policy logic is unchanged; none is given invented probability declarations, and the old public policies do not optimize the newly supplied stakes. In these new plain corridors, opportunistic cadence 1 reaches all five regular cells. Step 5 isolates evidence-and-stakes decisions; it is not another demonstration that all reactive controllers fail to survive the regular worlds.

Both projectors reach each regular A world in 18 commands and five cycles. In the A dead end, commit strands, while look stops safely after inspecting the missing depot. In B, both reach every regular world: commit uses 20 commands and five cycles; look uses 20 commands and six. Both strand in every B dead-end cell. The look policy obtains the bad news after retreat has become unaffordable. Its observation rule alone cannot produce stakes-sensitive refusal. The reference reaches every regular world and safely stops in every dead end, with privileged knowledge explicitly identified.

These controls clarify what Step 5 adds. Merely projecting food can support successful travel. Scheduling a useful observation can avoid a failure when a safe look exists. Where observation itself requires commitment, the decision also needs a belief about the missing food and an assessment of the consequences. The live comparison supports this last behavioral distinction in the tested cells; it does not claim that such arithmetic requires an LLM.

Source: `navigation-v0.16-stakes-baselines.json/.csv`, full baseline states, and the thirty-episode live aggregate.

## What the evolving maps show

The replay includes every control boundary in all thirty stakes episodes, all six gap-9 episodes and all four preserved v0.15 episodes. It separates the owned food model from sensor receipts still awaiting integration. Predicted food can be inspected before a test; refuted projections are visibly withdrawn or marked in conflict. Prepared routes, route forecast minima, reserve and public recovery are displayed alongside these claims. In the stakes episodes, the prospective probabilities and declarations shown at a boundary belong to the next recorded decision from that boundary, not to a retrospective explanation of the preceding move.

A recurring post hoc example is informative: several strong-evidence controllers initially generalize the three-cell spacing of the introductory depots to x=10. Its observed absence refutes that hypothesis. They then retain or rebuild a narrower association between station landmarks and food at the long-leg station. The experiment's assigned strong condition means three station-food confirmations and no earlier station exception; it does not guarantee that every additional analogy invented by a controller is true. Broken-evidence contexts also sometimes anticipate a refill without installing a formal patch projection. Stated probability, explicit map projection and causal influence on a searched plan are distinct records.

This is an observable record of explicit model construction through experience. The territory's geometry is still supplied, localization is exact, food is permanent, and the recurrence family is simple. The display is not a view into private language-model activations. Step 5 makes terrain costs exactly known to isolate evidence and stakes; it does not repeat a test of learning uncertain movement costs. The gap-9 study retains the v0.15 terrain-cost setting.

## Integrity, limits and the next discriminating test

Three separate v0.16 freezes preserve the deterministic predictions and policies, the gap-9 protocol, and the stakes protocol with its evaluator. Each preceded its own first live or deterministic decision. The source hashes still match. The original 4,945 v0.15 files are preserved byte for byte, with its four updated root entry files copied under `docs/V015_ROOT_*`. The release manifest records a different, retrospective inventory of all deliverables.

All 36 new live episodes are complete, with 213 accepted decisions, 664 physical commands and zero rejected submissions. Every one replays exactly, and all native ledgers and invariant audits pass. The four preserved v0.15 recordings also remain available. Navigation regression coverage currently comprises 267 passing tests. The delivered archive's relocation checks, file hashes, source-freeze verification and exact replay results are recorded in `VALIDATION.json` and `validation/v016-portability.json`; the independent postrun assessment is in `docs/V016_POSTRUN_REVIEW.md`.

The interactive presentation retains all 290 control-boundary frames across forty episodes. Its compact encoding preserves displayed values without frame downsampling; complete source records remain in the JSON aggregates and native sessions. Presentation checks execute controls across all frames, both truth-overlay states and widths 320, 736 and 1024. Static figures are rendered and visually inspected. These are JavaScript binding and minimal-DOM geometry checks, not a claim of browser screenshot or font-layout verification.

The fixed fee is an energy charge per accepted decision cycle. It is a useful affordability constraint, but not a measurement of actual thinking duration, token count or processor cost. Fresh contexts are independent conversational starts under a cooperative file-access contract, not isolated operating-system accounts. The experiment uses exact public geometry, deterministic physics, a small finite set of worlds and only three fresh contexts per live cell. No significance, general reliability or probability-calibration claim follows from those counts.

The probabilities and utilities are collected together in an explicitly scored task. Consistency with the stated expected-score rule could reflect accurate deliberation, adherence to a supplied formula, or co-adjustment of the report and choice. The prior-cycle probability helps establish temporal order when it names the same focal event, but it does not eliminate that limitation. No objective food prior is supplied, and the balanced truth allocation is an experimental control rather than a revealed environmental frequency. Proper calibration would need a prospectively specified stochastic generator or a larger independent set of probabilistic forecasts and outcomes.

The optional instruction ablation remains the clean next test of how much pattern invitation contributes. A separate next physical study should also include genuine positive cases for immediate-batch food dependence, and evidence levels that move beliefs across a fixed decision threshold if the aim is to test an evidence-driven change of choice. Neither extension has been silently added to this release. More complex unknown geometry, hierarchical self-similarity, changing terrain costs and real computation budgets remain future experiments.
