# v0.17: explaining the gap-9 exception advantage

Date: 3 December 2026. **Post hoc, descriptive analysis. No new live episodes, deterministic rollouts, planner calls, replays, or interventions.**

## Finding

The three live controllers reach the critical observation point with **2.30 energy**, while both projectors reach it with **2.10**. The newly disclosed replacement depot requires **2.20**, including a fresh decision fee. That difference explains why the live controllers can act on the exception and why `projector_look`, despite obtaining the right observation, cannot. `projector_commit` additionally passes the observation point inside a batch and attempts a meal at the empty predicted station.

The decisive 0.20 is created by **meal and decision timing before the exception is seen**. Each live controller ends a batch at the confirmed depot `[14,1]`, pays the next fee there, and immediately eats again. This replaces an east–west detour in the native prepared route and puts the later observation boundary one paid cycle earlier relative to that last refill. The records support intentional scheduling: all three decisions explain the detour and the altered fee schedule before execution. [L1–L3, decisions 4–7; C/K, decisions 4–8; source key below.]

Completion subsequently requires another revision. All three controllers eventually predict food at `[30,3]`; that prediction is false. Actual food at `[28,3]` is revealed in time and replaces the speculative continuation. Thus the result demonstrates effective scheduling and model revision on these traces. It does not demonstrate calibrated food probabilities.

## Population and trace key

The detailed comparison covers **five retained traces and 51 accepted decisions**: the three live exception contexts and the two deterministic projectors. The full-information reference is included only through its retained summary. Energy below uses ordinary units; the machine records use hundredths, so `230` means `2.30`.

| Trace | Outcome | Commands | Paid cycles | Movement cost | Decision fees | Successful meals | Final reserve |
|---|---|---:|---:|---:|---:|---:|---:|
| L1: live exception context 1 | Goal | 38 | 11 | 34.50 | 2.20 | 5 | 5.80 |
| L2: live exception context 2 | Goal | 38 | 11 | 34.50 | 2.20 | 5 | 5.80 |
| L3: live exception context 3 | Goal | 38 | 12 | 34.50 | 2.40 | 5 | 5.80 |
| C: `projector_commit` | Stranded | 32 | 8 | 30.00 | 1.60 | 3 | 0.10 |
| K: `projector_look` | Stopped | 29 | 9 | 28.00 | 1.80 | 3 | 1.90 |
| Full-information reference | Goal | 37 | 10 | 34.00 | 2.00 | 4 | 5.80 |

Final totals for a failed and a completed route are not efficiency comparisons. The matched checkpoint comparison below isolates the savings before the trajectories terminate or diverge. The earlier [gap-9 results](V016_GAP9_RESULTS.md) also show that the commitment projector already succeeds on the regular layout. The exception advantage means success beyond the retained public baselines on this fixed exception layout; all six live gap-9 episodes, regular and exception, succeeded.

| Key | Retained source and JSON pointer | Session |
|---|---|---|
| L1 | [Live aggregate](../results/v016/navigation-v0.16-gap9.json), `/runs/1` | `runs/v016/gap9/session-825ab2b686` |
| L2 | Same aggregate, `/runs/3` | `runs/v016/gap9/session-c0fb6fbadd` |
| L3 | Same aggregate, `/runs/5` | `runs/v016/gap9/session-f8a30015dd` |
| C | [Native projector traces](../results/v016/navigation-v0.16-projector-traces.json), `/traces/12/state` | Retained deterministic state |
| K | Same native traces, `/traces/13/state` | Retained deterministic state |
| Reference | [Fee sweep](../results/v016/navigation-v0.16-fee-gap.json), row with `gap=9`, `exception=true`, `decision_fee=20`, `policy="oracle"` | Summary only |

Decision numbers are zero based and refer to `events/<decision>`. A receipt `observation-023` is found at `observations/23`. Live map records are under `model_history`; projector map records are under `map_models`. Model and plan IDs are scoped to their trace and must not be treated as global identities. The [extracted JSON](../results/v017/navigation-v0.17-gap9-explanation.json) preserves source pointers, original rationales, anticipations, model updates, food-model records, retained recovery margins and receipt IDs. The [decision CSV](../results/v017/navigation-v0.17-gap9-explanation.csv) includes every decision, including the final zero-command stop.

## 1. Shared anticipation and shared cost learning

Both projectors capture the observed food at a station and extend it to later station landmarks. They use public packets and the same native planning engine as the live controllers. Their initial food claims are `projection-000` at `[14,1]`, `projection-001` at `[23,1]`, and `projection-002` at `[32,1]`, all at probability 1.00. The live controllers create the same initial locations at 0.75 in L1/L2 and 0.80 in L3. These claims are recorded in `map-002`, created at decision 1 in each trace. [L1–L3/C/K, map record `map-002`; projector definition in `studies/navigation_v016_baselines.py`.]

All five adopt the true rough-terrain cost, **1.25**, at decision 1. Their `execution-001` changes the initial rough point estimate of 1.00 to 1.25; plain cost remains 1.00. Differential cost learning therefore does not explain the eventual 0.20 reserve difference. The planner uses the adopted public cost model. It treats admitted food claims categorically for route feasibility; its stored policy says “strongest agreeing categorical confidence; no multiplication.” The lower live probabilities do not themselves create the pivotal route advantage, since the relevant predictions pass the selected planning thresholds. [All five execution histories, `execution-001`; retained conditional plans and their `policy_identity`.]

### The initial detour saves commands, but its energy difference is later erased

The projectors bootstrap through `[3,3]`: decision 0 executes `E,E,S,S`, and decision 1 executes `N,N,E,E`, reaching `[5,1]` at tick 8 with 0.85. The live contexts go directly along the top corridor and reach `[5,1]` at tick 4 with 5.10. L1/L3 split that approach as three moves plus one; L2 uses two plus two. All use two paid cycles to reach this depot. [L1–L3/C/K, decisions 0–1.]

The detour costs the projectors **four additional commands and 4.25 additional movement energy**. However, each trajectory then pays its third fee and eats at `[5,1]`. The live meal refills from 4.90 to 10.00 at tick 5; the projector meal refills from 0.65 to 10.00 at tick 9. Both continue `E,E,E` to `[8,1]` with 6.50 and then execute four east moves to `[12,1]` with 2.30. [Live `observation-005`; projector `observation-009`; decisions 2–3.]

Consequently, before decision 4, all five share the same **position `[12,1]`, reserve 2.30, and four previously paid cycles**. Their clocks and histories differ: the live tick is 12 and the projector tick is 16. This is a matched physical and budget checkpoint, not a claim that their complete public or native states are identical. The first refill erases the bootstrap energy difference; it cannot account for the later 0.20 advantage.

## 2. The decisive change is the boundary at the meal

At `[12,1]`, exact sensing already confirms the depot at `[14,1]`. The native prepared continuation contains an east–west movement after the first meal. All three live controllers explicitly cut the current batch after `E,E,EAT`.

L1’s decision 4 explains that it is “stopping at the depot rather than continuing the prepared east-west phase-adjustment detour” and that a new departure starting with a meal can preserve sensing at `[21,1]`. L2 and L3 state the same purpose in their own retained decisions. This is prospective reasoning inside the original recordings, although the present interpretation is post hoc. [L1–L3, decision 4, plan `plan-003`, map transition `map-004` to `map-005`.]

| Stage | All three live contexts | Both projectors |
|---|---|---|
| Shared checkpoint before decision 4 | Tick 12, `[12,1]`, 2.30 | Tick 16, `[12,1]`, 2.30 |
| Decision 4 | `E,E,EAT` → tick 15, `[14,1]`, 10.00 | `E,E,EAT,E` → tick 20, `[15,1]`, 8.75 |
| Decision 5 | `EAT,E,E,E` → tick 19, `[17,1]`, 6.50 | `W,EAT,E,E` → tick 24, `[16,1]`, 7.50 |
| Decision 6 | `E,E,E,E` → tick 23, `[21,1]`, 2.30; control returns at first disclosure | `E,E,E,E` → tick 28, `[20,1]`, 3.30 |
| Next physical move in the projectors | Already choosing a branch from disclosed food | Decision 7 first `E` → tick 29, `[21,1]`, 2.10; only K returns control here |

The live shortening invalidates the old prepared continuation’s fee schedule. The next public packet, at tick 15, says `route_validity.status="invalid"`, with reason “Insufficient reserve for the future decision fee before command 23.” All three explicitly replace it with `plan-004` at decision 5. The new plan starts with `EAT`, restoring the newly paid fee from 9.80 to 10.00, followed by three eastward moves. This is an observed route replacement, not an undocumented assumption that the old plan remains valid. [L1–L3, `/public_packets/5/route_validity`, decision 5, `plan-004`, `map-006`.]

The projectors retain their full requested batch through the depot and then return west to eat. At decision 4 they use `plan-005`; decision 5 uses `plan-006`. Their east–west detour adds two commands and movement cost 2.25. The loop is a consequence of the prepared route and its fee phase, not physical uncertainty about the depot. [C/K, decisions 4–5 and their plan records.]

### Exact energy accounting at the observation point

Measure from the **last** refill at `[14,1]` to the first physical arrival at `[21,1]`:

| Quantity | Live L1–L3 | Projectors C/K |
|---|---:|---:|
| Last refill receipt | `observation-016`, tick 16 | `observation-022`, tick 22 |
| Reserve after that refill | 10.00 | 10.00 |
| Movement to `[21,1]` | Seven east moves, cost 7.50 | Same seven east moves, cost 7.50 |
| Fees paid after that refill and before disclosure | 0.20: decision 6 | 0.40: decisions 6 and 7 |
| Reserve at first disclosure | **2.30** | **2.10** |
| Fresh fee + `S,S,EAT` to disclosed `[21,3]` | **2.20** | **2.20** |
| Branch margin if control is available | **+0.10** | **−0.10** |

This is directly reconciled receipt arithmetic: `1000 − 750 − 20 = 230` versus `1000 − 750 − 40 = 210`. The seven east moves include two rough cells and five plain cells. The live critical receipt is `observation-023`; both projectors’ is `observation-029`. For C, the entry margin is an arithmetic comparison at a physical position inside a batch, not an actual decision opportunity. [L1–L3/C/K, these receipts and intervening event fees.]

At that matched physical point the live controllers have used **23 commands and seven paid cycles**, compared with **29 commands and eight cycles** for the projectors. The six-command saving consists of four bootstrap commands and two detour commands. The live boundary at the sensor entry uses a full four-command batch. The pivotal short batch happened earlier, at the confirmed meal. “Shorter batches win” would miss the mechanism.

## 3. Why the two projectors fail differently

At `[21,1]`, the radius-2 receipt simultaneously reveals that `[23,1]` has **no food** and that `[21,3]` **has food**. This is the same relevant revelation in all five traces.

**Commit:** At tick 28, `[20,1]`, with 3.30, C requests `E,E,E,EAT`. The first command creates the revealing `observation-029`, but control does not return there. The remaining commands reach `[23,1]`; the meal fails with `failure="no_food"` in `observation-032`. Its remaining 0.10 cannot pay the next 0.20 decision fee, so it strands. The policy has no subsequent decision at which it could integrate the refutation or withdraw `projection-001`. [C, decision 7, `plan-008`, receipts 29–32.]

**Look:** K requests only the first `E` at the same tick-28 boundary, exactly following its sensor-entry rule. At tick 29 it receives the refutation and alternative depot with 2.10. At decision 8 it integrates the evidence and withdraws `projection-001`, producing `map-009`, but cannot afford the two plain moves plus fresh fee needed to eat at `[21,3]`. It stops; the stop decision costs 0.20 and leaves 1.90. Its recorded rationale is “No supported continuation or observed-depot recovery has been established.” The defect is insufficient reserve when useful information arrives, not failure to notice or retract the false food claim. [K, decisions 7–8, `observation-029`, `map-009`.]

The retained `stopped` outcome uses the original gap-9 engine’s stop semantics. It should not be reclassified as a safe scored stop under the later stakes protocol.

**Live:** All three return at tick 23 with 2.30 and replace the stale eastbound route. Decision 7 executes `S,S,EAT,E`: the fresh fee and two plain moves leave 0.10, the confirmed meal restores 10.00, and one eastward move ends at `[22,3]` with 9.00. [L1–L3, decision 7, `plan-005`, `observation-024` through `observation-027`.]

### What the recovery margin does and does not mean

Before the revealing approach, the retained boundary certificate at tick 19, `[17,1]`, gives a return to already observed `[14,1]` costing 3.70 against reserve 6.50: margin +2.80. After the approach, the tick-23 certificate gives margin +0.10 to the **newly disclosed** depot `[21,3]`. The known-food set has changed. The latter margin does not establish that the entire approach retained a guaranteed retreat to the old depot. [L1–L3, `control_boundaries/6` and `/7`.]

The recording demonstrates that the real replacement depot was usable at the returned boundary. It does not demonstrate safe recovery had both the station and replacement location been empty. Treating survival here as proof that the earlier uncertain leg was calibrated would confuse the realized layout with the evidence available before commitment.

## 4. Each controller’s later completion, including its false forecast

All three initially withdraw the failed station claim at `[23,1]` and the untested continuation at `[32,1]`, but their subsequent modeling differs. These are explicit map operations, not a visual interpretation imposed on their paths.

| Context | Revised model and route | How the final route becomes supported |
|---|---|---|
| L1 | At decision 7, `map-008` captures `pattern-001`: food offset `[-2,+2]` from the empty station. It creates `projection-004` at `[30,3]`, probability 0.60, and reinstates `[32,1]` as `projection-003`, also 0.60. The rationale calls these alternative hypotheses. Searched `plan-005` uses the lower route. | At decision 9, tick 31, `[26,3]`, the receipt reveals actual food `[28,3]`. `map-010` withdraws both unneeded predictions; observed `plan-006` finishes through `[28,3]`. |
| L2 | At decision 7, `map-008` captures the same shifted feature, but projects only `[30,3]`, as `projection-003` at 0.60. Searched `plan-005` follows the lower corridor. | At decision 9, tick 31, `[26,3]`, actual food `[28,3]` replaces the speculative resource. `map-010` withdraws `projection-003`; observed `plan-006` completes. |
| L3 | At decision 7, `map-008` captures the actual lower depot but makes no new projection. Literal `plan-005` reaches `[22,3]`. Decision 8 uses literal `plan-006` to inspect to `[25,3]`, reserve 5.80, while retaining a supported retreat. At decision 9, `map-010` projects `[30,3]` as `projection-003` at 0.55; searched `plan-007` advances three moves to the sensor entry at `[28,3]`. | At decision 10, tick 33, `[28,3]`, receipts establish food underfoot and no food at `[30,3]`. `map-011` withdraws the prediction and observed `plan-008` eats here and completes. |

For L1/L2, actual `[28,3]` food first appears in `observation-031`, delivered at the tick-31 control boundary. Absence at `[30,3]` first appears in `observation-033` and is delivered at tick 35, after the prediction has already been withdrawn as unnecessary. L3 physically receives the same food disclosure at tick 31 inside its three-command batch, but obtains control at tick 33, when absence at `[30,3]` is also disclosed. It has 2.60 and can eat at its current cell after paying the next fee. [L1–L3, these receipts and decisions 9–10.]

The stored native shadows without projected food are unreachable for L1/L2’s searched `plan-005` and L3’s searched `plan-007`. Thus the new food claims influence those particular conditional preparations. L3’s earlier literal inspection plans have reachable shadows and do not require the new claim. None of these existing plan-level shadows proves that the final episode could not succeed without the revised projection: that would require an episode-level intervention, which was not performed here.

All three finish after **33 successful movement commands and five meals**, with no failed moves. L3 pays one additional cycle, but its later meal recovers 0.20 more energy; the final reserve is therefore the same 5.80. Its extra look is affordable on this recorded schedule. That does not make additional looks free in general. [L1–L3, metrics and meal receipts; meal gains 32.50, 32.50 and 32.70 respectively.]

## 5. Attribution and limits

The shared engine performs resource-state search, checks prepared routes, exposes stale fee schedules, executes actions, and produces exact expenditure and sensor receipts. The controller chooses the food hypotheses and planning request, the command count, when to replace a route, and how to respond when observations contradict the map. The decisive live contribution in this comparison is coordinating those choices: terminate at the meal, restore the next fee before departure, return at the useful sensing cell with sufficient reserve, then replace the refuted route. L3 additionally authors short literal inspection routes before introducing its next hypothesis.

The source plans identify a search objective of fewest prepared commands and a four-command future fee cadence. They do not show a planner that jointly optimizes all possible future controller batch schedules. The live route correction is therefore a specific improvement around the planner’s scheduling assumptions. It does not establish that a simple deterministic rule augmented with the same meal-boundary scheduling would fail. No such additional baseline or intervention was run for this analysis.

Three distinct levels of evidence should remain separate:

1. **Recorded facts:** commands, fees, meals, model changes, stated intentions and the times at which observations reached control.
2. **Exact local explanation:** the 2.30/2.10 reserves and 2.20 refill requirement establish why the disclosed branch is affordable for live and unaffordable for look at their recorded boundaries.
3. **Unresolved broader claims:** necessity of the revised food projection, a general advantage over strengthened simple policies, and calibration of the numerical beliefs. Three successful trajectories on one fixed layout do not resolve these claims, especially when their later projected depot is absent.

This closes the gap-9 mechanism question with retained evidence. The advantage rests on scheduling and revision interacting with a favorable revealed resource, while the numerical food beliefs remain unvalidated.

## Reproduction and integrity

Run the read-only analysis from the project root:

```bash
python3 -m studies.navigation_v017_gap9_explanation
```

The script imports only the Python standard library. It reads the four retained v0.16 JSON files, asserts all five whole-episode energy ledgers, checks every receipt transition, reconciles the seven post-refill moves and subsequent fees, and exports all 51 decision rows. It records SHA-256 digests of the inputs and checks that the bytes remain unchanged. No simulator, controller, planner or replay runner is imported or called. All artifacts from v0.16 remain unmodified.
