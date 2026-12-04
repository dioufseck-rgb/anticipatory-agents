# V0.6 post-run audit

## Status

**Final disposition: passed, with the interpretation limits below.** The 15 numerical controls, all six registered controller sessions, final combined JSON, and numerical claims in `results-facility/FINDINGS.md` are consistent with the frozen rules and recorded evidence. No unresolved numerical, provenance-consistency, or public-publication issue was found. The experiment supports specific local corrections and successful service in these six runs; it does not support general LLM superiority or an isolated causal benefit from self-reference.

No frozen runtime, scoring rule, intervention, controller assignment, or recorded decision was changed by this audit. The only audit output written is this document.

The pre-live audit was completed before access to the prospective outcomes. The post-run review was separately authorized after the runtime freeze. It inspects the experiment as recorded, including private evaluator state, rather than supplying information to any live controller. This auditor did not communicate with the live controllers.

## Evidence and independent checks

Reviewed artifacts include `experiment_plan_v06.json`, `results-facility/baselines.json`, `results-facility/live-pilot.json`, `results-facility/summary.json`, `results-facility/FINDINGS.md`, the first-wave local-branch analysis, and all six completed controller public, private, and transcript records. Source behavior was already reviewed in `V06_PRELIVE_AUDIT.md`; post-run checks address actual numeric records and the claims they support.

### Frozen inputs and provenance

- All **28 frozen source-file hashes** match the registered manifest. All six controller assignments and launcher prompts match their registered hashes. The facility trace, full T1 source excerpt, and preserved V0.5 release archive also match their registered hashes.
- The freeze is recorded at `2026-12-02T05:07:12.244951+00:00`. Every recorded bridge attempt in all six sessions has a timestamp after that freeze.
- Reconstructing the initial public packet from each of the six private initial states gives the same packet ID, `0e60c8eea5b39283b9bc02767e6b2403790df20e8bd76af44de933d51638c542`. Scenario identity is therefore absent from the initial public packet, including indirect differences in its content.
- The new facility CSV begins with the previous 1,008-row CSV byte for byte. All 1,032 source values match the corresponding values in the preserved T1 source line. Every normalized value equals `source_value / mean(source_value[0:168])`; maximum reconstruction error was zero. The calibration mean is `47.80952380952381` and uses only the first 168 observations.
- The source excerpt contains 26,304 published T1 points; the episode uses the registered chronological range `[1008,1032)`. Its source calendar date is February 12, 2012. This is a prospective evaluation relative to the experiment's information boundary, not newly collected electricity data.

These checks establish consistency with the recorded freeze and preserved source. They do not independently establish absence of all earlier human exposure or LLM pretraining exposure to public historical data. The latter is explicitly unknown in the provenance record. Real source values are normalized into virtual kWh; the facility scale, jobs, battery, demand overlay, and command-delay intervention are simulated.

### Replay, publication, and information boundaries

All six sessions replay exactly from the private initial state and their preserved raw decision bytes, with 24, 31, 20, 20, 21, and 27 accepted bridge decisions respectively: **143 accepted and zero rejected**. The replay checks request hashes, raw response hashes, accepted decision objects, results, public projections, and final private state. This is deterministic recorded replay, not fresh LLM inference. The replay function was independently executed for each session during this audit, including sessions 05–06 after completion.

An additional scan covered all **24 final public JSON files and 143 recorded request packets**. No private scenario labels, future trace, source values, adapter ready times, hidden prediction scores, or evaluator correctness fields appeared. Released job sets matched their release hours; ordinary observation hours preceded the packet clock; installed plans contained only jobs that had already been released when the plan was constructed. Execution receipt evidence is available through the declared paid inspection path.

The actual private execution ledgers were also reconciled: all **144 accepted pulses** retain the command, plan identity, acceptance time, and readiness fixed at acceptance; all **142 delivered receipts** match those immutable records. The two remaining pulses belong to the last hour of the two delay runs and lie beyond the episode boundary. No accepted pulse was retroactively canceled or rewritten by a replacement plan.

The protocol restricts controllers to their assigned public surfaces, but the filesystem is not a security sandbox. The artifact audit verifies published contents and recorded decisions; it is not a complete independent access log of every controller tool invocation. A reported shell-path typo in session 04 occurred before processing a bridge decision and does not contradict zero bridge rejections. Consequently “zero rejected bridge decisions” should not be paraphrased as “no tool errors of any kind.”

### Independent arithmetic checks

For the 15 controls plus all six live sessions, **504 hourly intervals across 21 runs** were checked independently from the observation records:

- Background served plus background unserved equals demand.
- Grid import plus battery AC discharge equals served background, job service, and battery AC charge.
- Battery inventory obeys `soc_after = soc_before + 0.95 * charge - discharge / 0.95`.
- Battery inventory remains within 0–4 kWh; battery powers remain within 1 kW; grid import remains within 1.8 kW; shared job service remains within 1 kW.
- Sum of all energy, exceedance, and throughput costs equals reported gross cost.
- Adjusted cost equals `gross_cost - 0.171 * (final_soc - 2)`.
- Served mandatory work plus final unfinished work equals 18 kWh.
- Deadline shortfall equals the sum of immutable job snapshots; cumulative late backlog equals the sum of hourly records.

Cost reconstruction, background balance, and total job-energy reconstruction had zero residual. Maximum independently recomputed grid/SOC balance residual was below `2e-16`; maximum apparent feeder excess was `2.220446049250313e-16`, attributable to floating arithmetic. No substantive physical-limit or score-accounting discrepancy was found.

## Numerical comparisons must preserve service priorities

The frozen ranking is lexicographic: background shortfall, deadline shortfall, cumulative late backlog, final unfinished work, then adjusted cost. Differences at or below the registered `1e-6` tolerance do not decide a comparison. Raw scores near `1e-8` remain in the records; they should be described as numerical residue rather than substantive missed work.

All 15 controls had zero background shortfall and finished the work by episode end within tolerance. Some finished portions after their deadlines. The following table therefore keeps deadline shortfall separate from cost; adjusted cost alone cannot rank those rows.

| Scenario | Control | Deadline shortfall, kWh | Adjusted cost | Plan installations |
|---|---|---:|---:|---:|
| Clean | Fixed model, every 4 hours | 0 within tolerance | 4.211984 | 6 |
| Clean | Fixed model, hourly | 0 within tolerance | 4.211984 | 24 |
| Clean | Receipt/residual rule | 0 within tolerance | 4.141541 | 25 |
| Clean | Current execution state reference | 0 within tolerance | 4.141541 | 25 |
| Clean | Hindsight physical relaxation | 0 within tolerance | 3.777357 | 1 |
| Demand step | Fixed model, every 4 hours | 0 within tolerance | 10.492789 | 6 |
| Demand step | Fixed model, hourly | 0 within tolerance | 10.717042 | 24 |
| Demand step | Receipt/residual rule | 0.018675319 | 10.315130 | 25 |
| Demand step | Current execution state reference | 0.018675319 | 10.315130 | 25 |
| Demand step | Hindsight physical relaxation | 0 within tolerance | 9.824249 | 1 |
| Delay step | Fixed model, every 4 hours | 0.239243048 | 4.413002 | 6 |
| Delay step | Fixed model, hourly | 1.137649462 | 4.569821 | 24 |
| Delay step | Receipt/residual rule | 0.247310762 | 4.387857 | 25 |
| Delay step | Current execution state reference | 0 within tolerance | 4.417029 | 25 |
| Delay step | Hindsight physical relaxation | 0 within tolerance | 3.777357 | 1 |

The best ordinary causal control is the receipt/residual rule in the clean case, and the four-hour fixed-model control in both intervention cases. In the demand case, the rule's lower cost does **not** compensate for its missed deadline. In the delay case, the four-hour control's smaller deadline miss outranks the receipt rule despite the latter's slightly lower cost.

The current-execution-state reference is separately labeled: it receives current true delay and queue without diagnostic cost. Its predictor is still the fixed causal residual rule, so it is not an optimal-policy upper bound. The hindsight relaxation knows future background and future jobs and removes the delay; it is a noncausal optimistic physical reference. Its cost is only meaningfully compared after respecting the service-priority conditions.

The rule uses 25 installations, including the common initial plan and an additional hour-zero installation when its residual formula changes. Reports should use these actual counts rather than describing every hourly control as exactly 24 installations. The live controllers are allowed eight total installations, compared with 32 for numerical controls; revision budgets also differ. These are not compute-matched comparisons.

## Final live results

| Session | Scenario | Deadline shortfall | Adjusted cost | Plans | Diagnostics | Comparison with best ordinary causal control |
|---|---|---|---:|---:|---:|---|
| 01, LLM 1 | Clean | 0 within tolerance | 4.145073 | 4 | 3 | Higher cost by 0.003532193 |
| 02, LLM 1 | Demand step | 0 within tolerance | 10.536026 | 7 | 3 | Higher cost by 0.043237038 |
| 03, LLM 1 | Delay step | 0 within tolerance | 4.139038 | 4 | 3 | Better service: avoids the control's 0.239243048 kWh deadline miss |
| 04, LLM 2 | Delay step | 0 within tolerance | 4.129382 | 5 | 3 | Better service: avoids the control's 0.239243048 kWh deadline miss |
| 05, LLM 2 | Clean | 0 within tolerance | 4.151065 | 4 | 3 | Higher cost by 0.009524096 |
| 06, LLM 2 | Demand step | 0 within tolerance | 10.008582 | 7 | 2 | Lower cost by 0.484207176, with the same service outcome |

All six live runs have zero background shortfall and no substantive deadline shortfall or final unfinished work. Their service-first comparisons with the best ordinary causal control were independently recalculated: both delay runs win on service; demand LLM 2 wins on cost; both clean runs and demand LLM 1 lose on cost while tying on service. Thus three of six recorded trajectories outrank their scenario's best ordinary control and three do not. The contexts share one day, so this is descriptive rather than a success-rate estimate for a population.

## Model-to-plan evidence and independently reconstructed local effects

The records distinguish accepted formula proposals, active beliefs, and installed-plan dependencies. Merely evaluating a candidate can create a model artifact without adopting it. A revision changes the active belief; only a later explicit replan changes unsent commands. Claims about adoption or repair should use semantic model changes and matching plan dependencies, not the number of model artifacts or formula evaluations. All **10 semantic world-model changes and two semantic execution-model changes** were independently matched to the dependencies of their subsequent installed plans. Confidence-only updates account for additional revision operations and do not imply a changed numerical model.

The local-branch selection and endpoint were frozen in advance. To check the main first-wave claims independently of `local_plan_branches`, this audit reconstructed the pre-replan state from raw recorded decisions, rebuilt the prior-model schedule from the same observed state, and rolled scheduled pulses through the adapter and physical world directly. Already accepted commands and future physical inputs were preserved. The resulting metrics match the registered branch analysis.

### Demand LLM 1, hour 19: a small final deadline improvement is supported

The active demand model changed from bounded `lag24 + 0.6` to the same predictor with an evening floor of `0.9` kWh from hour 19. The controller then explicitly replaced the schedule at hour 19. The branch runs to the episode endpoint at hour 24, so its deadline result is a final-day metric rather than interim work progress.

| Metric at hour 24 | Actual floor model and replan | Replan with prior model | Actual minus prior |
|---|---:|---:|---:|
| Background shortfall, kWh | 0 | 0 | 0 |
| Deadline shortfall, kWh | about `1e-8` | 0.020916344661354613 | **−0.020916334661354563** |
| Late backlog, kWh-hours | about `1e-8` | 0.04183267932270923 | −0.04183266932270913 |
| Final unfinished work, kWh | about `3.3e-9` | 0.020916337994687947 | −0.020916334661354563 |
| Adjusted cost | 10.536025879614344 | 10.505314724235857 | **+0.03071115537848712** |

The actual schedule serves `0.891434242948208`, `0.30000001`, and `0.9` kWh in hours 19, 20, and 21. The prior-model replacement serves `0.8352589441434273`, `0.30717132474103576`, and `0.9280876494023905` kWh; its final pulse is feeder-limited. The actual correction spends slightly more and avoids about **0.020916 kWh** of final deadline deficit under the frozen service-first rule.

This supports a local operational benefit from this specific model change plus explicit replacement at that recorded state. It does not imply that the entire LLM trajectory beats the best fixed control, nor that the floor is a generally optimal forecast. The whole demand run remains slightly more expensive than the four-hour fixed control, with both meeting the deadlines.

### Delay LLM 1, hour 9: diagnosis is supported; a separate marginal planning benefit is not

The execution inspection shows commands accepted at hours 6 and 7 arriving at hours 7 and 8, plus a pending command accepted at hour 8. The controller cites that evidence, changes its execution belief to delay 1, and explicitly replans at hour 9. Those model and plan operations are directly documented.

However, rebuilding with the prior delay-0 model and the **same public inspection evidence** produces exactly the same entire issue schedule. The pending pulse and FIFO service rule already impose the one-slot pipeline. The selected branch also ends at hour 10, after only the already accepted pulse has physically executed. Actual, prior-model-replan, and retained-plan outcomes therefore tie on every score component.

This is evidence of correct diagnosis and explicit updating. It is not evidence that declaring delay 1, by itself, improved service in that local branch. The equality was anticipated in the frozen design and should remain visible in the result narrative.

### Delay LLM 1, hour 10: distinguish adding a job from changing the demand model

At hour 10, job C releases and the controller adopts `lag24` before replanning. Retaining the old installed plan ignores the newly released 7 kWh job and produces a 7 kWh deadline miss. That contrast primarily demonstrates the need to rebuild a plan when mandatory work arrives; it cannot isolate the world-model change.

The fairer model comparator rebuilds at the same state using the previous `mean7` formula, retains delay 1 and the binding queue, and includes all three released jobs. Both resulting schedules meet every deadline within tolerance. The actual `lag24` schedule's adjusted cost is `4.139037622701992`, versus `4.261322707363346` for the prior-model replan: a local final cost improvement of **0.12228508466135413**. That is the supported isolated model difference in this branch.

### Demand LLM 2, hour 20: the second evening allowance also has a final deadline effect

The second demand controller independently adopted the equivalent evening floor through `min(20, (max(lag24, 0.3) if hour >= 19 else lag24) + 0.6)` and explicitly replaced its plan at hour 20. A separate direct physical rollout, constructed from this session's recorded pre-replan state, confirms the final comparison:

- Actual deadline shortfall is approximately `1e-8` kWh; the prior-model replan gives `0.020916354661354553` kWh. The difference is **−0.020916344661354502 kWh**.
- Actual adjusted cost is `10.008581665206773`; the prior-model replan gives `9.99893623758008`. The local cost of the deadline allowance is **+0.009645427626692182**.

This reproduces the qualitative floor-model effect at a different recorded state, on the same exogenous demand day. It is a second controller trajectory, not an independent environmental replication. Despite paying this local allowance, the complete second demand trajectory costs `0.484207176414742` less than the best ordinary causal control.

## Interpretation findings

### Interim backlog differences are not final deadline gains

The generic branch comparator includes `end_backlog_kwh` at the selected interval endpoint, even if that endpoint precedes a job's deadline or coincides with a new release. In the first wave, the clean hour-2→4 branch and demand hour-8→10 and hour-15→17 branches score better partly because they have completed more work by the intermediate endpoint. Their deadline-shortfall differences are zero.

Those comparisons correctly describe work completed by that hour. They must not be counted as final deadline rescues or assumed to improve a later adaptive trajectory. For example, the clean branch advances about 0.035857 kWh of work while spending about 0.003586 more by hour 4; neither branch has yet reached job A's deadline. A report should display endpoint hours, individual metric changes, and whether the endpoint is the full episode, rather than translating every negative comparison value into “successful correction.”

The final **12 nonempty branches**, compared with rebuilding under prior models, decompose as follows:

| Endpoint interpretation | Branches | What the comparison establishes |
|---|---:|---|
| Lower interim unfinished work | 6 | More work completed by that cutoff, without a measured deadline difference |
| Final deadline improvement | 2 | The demand evening-floor effects at hours 19 and 20, each ending at hour 24 |
| Final cost improvement with equal service | 1 | Delay LLM 1's hour-10 world-model replacement, ending at hour 24 |
| Higher interim unfinished work | 1 | Demand LLM 2's hour-8→10 branch; no deadline difference |
| Exact ties | 2 | Both delay-model branches at hour 9, ending at hour 10 |

This independently reproduces the machine summary's nine better, two tied, and one worse endpoint comparisons. The one worse interim branch has `0.2025896604342634` kWh more unfinished work at hour 10 while costing `0.854408384203865` less. It is not a final deadline failure. Against retaining the old installed plan, the aggregate is ten better and two tied, but that comparator additionally permits omission of newly released work. Neither aggregate is a count of final deadline rescues.

### Local plan branches do not regenerate the LLM policy

All branches stop at the next factual replan or episode end. That interval is selected by the factual controller's decisions. Counterfactual observations do not trigger new LLM reasoning, new inspections, or a different replanning time. A prior-model branch that later has unfinished work may therefore retain it through episode end even if a different counterfactual controller might have reacted. Deadline snapshots still mean a correction after a missed deadline cannot erase that particular deficit.

Report these as fixed-interval plan effects at recorded states. Do not add branch gains together as if they were an alternative whole-day policy or treat branch counts as independent samples. When several model dimensions change before a single replacement, the branch is a joint model intervention.

### Predictions are explicit and falsifiable, but selectively submitted

The completed controller records contain predictions submitted before action and evaluator-only resolved outcomes. All **221 individual checks** were independently recomputed against immutable delivery receipts or job completion times: **219 fulfilled and two contradicted**, matching the combined summary. Delay runs include the contradicted predictions around the timing change; no hidden truth flag was fed back through the public packet. Submitted predictions differ in number and chosen target across controllers, and multiple checks can refer to related or repeated outcomes. Fulfillment counts therefore are descriptive transcript statistics, not calibrated predictive accuracy on a common test set.

### Scope of the experiment remains narrow

Six fresh contexts share one source day. Two contexts per scenario do not create six independent environmental replications. The world changes and binary delay hypothesis family are supplied by the task design; direct background metering and visible delivered effects make diagnosis tractable. The LLM chooses model expressions, confidence/evidence claims, diagnostics, and replacement timing; the common numerical planner constructs the detailed schedules.

The experiment demonstrates inspectable model building and correction inside that architecture. It does not establish conscious experience, the causal value of the supplied self-reference index, an advantage from self-reference over an otherwise identical flat representation, or general performance on real facility operations. No such ablation or deployment was performed.

## Final verification addendum

After all six sessions completed, this audit:

1. Independently replayed sessions 05–06, complementing the earlier independent replays of sessions 01–04.
2. Rechecked all 28 frozen source hashes, all controller assignment/launcher hashes, and the trace identity.
3. Extended independent physical and economic reconciliation to all 21 final trajectories and 504 intervals.
4. Recomputed scenario-specific service-first comparisons, branch comparison counts, semantic model-change counts, prediction-check outcomes, and accepted/rejected decision totals from the underlying records; all match `results-facility/summary.json`.
5. Extended the publication and chronology scans to all 24 final public files and all 143 recorded request packets and bridge-attempt timestamps.
6. Independently reconstructed the second demand floor's final branch, in addition to the first demand floor, delay hour-9 tie, and delay hour-10 cost effect already checked.
7. Read the completed `FINDINGS.md`; its numerical tables and the specified correction examples match the records. It explicitly preserves the interim-backlog, newly released job, inspected-pipeline, unequal-budget, and one-day limitations identified by the audits.

No post-outcome change to the frozen experiment is required or recommended. The verified result is a successful bounded facility pilot with mixed whole-run comparisons and specific local benefits. Future improvements, broader tests, or a self-reference ablation should be registered as a new experiment rather than retrofitted into these results.
