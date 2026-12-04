# v0.15 postrun review

## Status and evidence boundary

All four retained live episodes reached the goal. Independent deterministic replay reproduces every recorded transition, public view and final state. Fresh evaluation matches each saved evaluation; all public invariant audits and private receipt-truth audits pass, and every energy ledger reconciles. There were 37 accepted control cycles, 122 physical commands, 108 successful moves, 14 successful meals, and no rejected submissions or failed movements.

The source freeze remains intact:

`5c3f696c39a6c7e871e7d28d972fe4138e7eff6ba3e6d3ea4703ebe802d62ee4`

This review and the batch probe are **posthoc analyses**, written after the live outcomes were known. They are outside the prelive freeze. The probe invokes no actor and creates no additional live trial. It leaves the frozen implementation and all retained session files unchanged.

The reproducible evidence is [navigation-v0.15-batch-counterfactual.json](../results/v015/navigation-v0.15-batch-counterfactual.json), produced by [probe_navigation_v015_batch.py](../scripts/probe_navigation_v015_batch.py). Its `all_live_runs_independent_audit` section retains per-run replay results, record hashes, forecast histories, accounting and model evidence; `branches` contains the complete local intervention records and public recovery certificates.

## Four descriptive trajectories

Energy values in this review are ordinary units; native records use integer hundredths. Capacity is 10.00 and each accepted control cycle costs 0.20.

| Fixture | Physical commands | Control cycles | Moves / meals | Final energy | Food forecasts correct / tested |
|---|---:|---:|---:|---:|---:|
| `gap6_regular` | 27 | 8 | 24 / 3 | 1.60 | 3 / 3 |
| `gap6_exception` | 27 | 8 | 24 / 3 | 1.60 | 2 / 3 |
| `gap8_regular` | 34 | 11 | 30 / 4 | 7.80 | 3 / 3 |
| `gap8_exception` | 34 | 10 | 30 / 4 | 5.80 | 2 / 4 |

All 13 committed food forecasts were eligible, later disclosed, and unique within their episode. Ten were correct and three falsely predicted food. All were positive food claims, so this sample does not test the quality of explicit absence predictions. The observed accuracy is a description of these claims; 13 dependent locations across four selected worlds are not 13 independent trials or a calibration study.

The three false claims were `[17,1]` in `gap6_exception`, and `[21,1]` plus `[27,3]` in `gap8_exception`. The last matters: the agent projected a lower depot at `[27,3]` with probability 0.60 at decision 6, withdrew that projection at decision 8 after finding a sufficient observed depot at `[25,3]`, and subsequently received the empty `[27,3]` observation. **Withdrawal retained the failed forecast in the score.** Two other withdrawn-before-disclosure forecasts later proved correct, and those also remain scored. Survival therefore does not imply that every surviving agent's analogy was sound.

Each agent explicitly adopted the rough-terrain cost of 1.25 at decision 1, supported by the first two rough-movement receipts. Before adoption, eight rough moves across the four episodes were underestimated by 0.25 each. All 96 moves dispatched under the adopted cost model were predicted exactly. This demonstrates the declared fixed-terrain learning mechanism. It does not establish general learning of a changing body or uncertain transition law: the protocol guarantees a constant terrain cost, and current reserve is observed exactly.

Five searched preparations changed path and feasibility when food projections were removed from the same-state shadow. This establishes influence of the explicit food-model channel under the implemented planner. It does not isolate a causal episode benefit, and there is no separate self-model ablation from which to infer the causal value of cost learning.

## Local batch intervention: what one extra move changed

The selected point is decision 5 of `gap8_exception`, before execution at tick 19, position `[18,1]`, reserve 4.30. The agent already holds `plan-002`, whose next commands are `E, E, E, EAT`. Its actual action integrates pending evidence and executes one command, deliberately returning at the sensor boundary before proceeding to the predicted depot at `[21,1]`.

The posthoc probe reconstructs the exact prefix from the recorded initial state and five preceding actions, checking every pre-state, request, result and post-state digest. The reconstructed prefix digest is:

`74ec59f907c392178862414d209753f44575288570759652be145a980b1e8b0b`

The original public packet digest is:

`547f8fefd79edb197ff9cdd8f8d883ba912aa0010051a72838587490dcbbb0c3`

On independent copies of that state, the probe varies **only `execute`**, from 1 to 4. The submitted rationale, anticipation, updates and packet binding remain unchanged. The prepared route, private world, reserve, models, and every past evidence and forecast record also remain unchanged. The original text is mechanically retained to isolate the action change; it is not a newly elicited endorsement of the longer actions.

| Execute count | Commands attempted | Control returns at | Energy | Native status | Minimum established recovery cost | Recovery margin |
|---:|---|---|---:|---|---:|---:|
| 1, observed action | `E` | tick 20, `[19,1]` | 3.10 | active | 2.20 | +0.90 |
| 2, posthoc | `E, E` | tick 21, `[20,1]` | 2.10 | active | 3.20 | −1.10 |
| 3, posthoc | `E, E, E` | tick 22, `[21,1]` | 1.10 | stranded | 4.40 | −3.30 |
| 4, posthoc | `E, E, E, EAT` | tick 23, `[21,1]` | 1.10 | stranded | 4.40 | −3.30 |

The one-command branch reproduces the recorded post-state exactly, including digest:

`089ad8a4a3cfb1c2e02255864edd8885325fbeade48b6c19e7d974dc4d9c0da3`

Every branch first discloses the same resource facts at tick 20 and `[19,1]`: the predicted `[21,1]` depot is absent, and `[19,3]` contains food. At that instant the reserve is 3.10. An immediate-control recovery certificate uses `S, S, EAT`: two plain moves plus a fresh control fee cost 2.20, leaving 0.90 before refill. The certificate uses public evidence and previously learned cost bounds, not hidden rescue.

With `execute=2`, the controller receives that evidence only after another eastward move. Returning to the observed depot then needs three moves and one fee, or 3.20, exceeding the remaining 2.10. This branch is still natively **active**; the result is loss of an established recovery certificate, not immediate terminal stranding. With three commands the agent reaches `[21,1]` with 1.10, below the 1.20 needed to buy a new cycle and the cheapest move. With four commands it additionally attempts the already-prepared EAT, which fails because the depot is absent. Both branches terminate stranded under the frozen dynamics.

This is a local causal intervention within the deterministic simulator: at this recorded state, increasing the number of commands executed along the same prepared route before returning control removes a recoverable option, and three or four commands are terminal. It excludes adaptive replanning inside the batch, which the native interface does not permit. It does not show that every longer-batch policy would fail, that this one decision caused the full live success, or that an LLM population reliably makes the same choice. Selecting this episode and intervention after observing the traces also rules out treating it as a preregistered effect estimate.

## Baseline comparison and limits

All 36 retained baseline rows on the same four fixtures were independently reproduced from the frozen policy code. The full retained sweep covers 16 fixture variants and 144 policy runs; the separate on-path controls contain 36 runs.

| Frozen policy on the four live fixtures | Reached goal | Stranded | Intentionally stopped |
|---|---:|---:|---:|
| Each of `threshold_2` through `threshold_5` | 0 | 4 | 0 |
| `threshold_6` | 2 | 2 | 0 |
| `opportunistic_1` | 2 | 2 | 0 |
| `opportunistic_4` | 1 | 3 | 0 |
| `observed_resource` | 2 | 0 | 2 |
| Privileged `oracle` | 4 | 0 | 0 |

The observed-resource planner completes both gap-6 worlds and intentionally stops in both gap-8 worlds. Those stops must remain distinct from deaths. Threshold 6 succeeds in `gap6_regular` and `gap8_exception`; its failure in `gap8_regular` already cautions against a simple monotonic interpretation of a spacing-to-capacity curve. Thresholds are a predeclared sensitivity family, not a training-selected best reactive controller. Policy cadence, eating rules, terrain costs, branch geometry and decision fees all affect the outcome.

The four live trajectories use the same number of physical commands as the corresponding privileged oracle rollouts, with respectively 1, 1, 2 and 1 additional control cycles. This is a matched description of these traces, not an LLM reliability estimate, a causal efficiency estimate, or a proof of global optimality. Oracle successes establish feasible witnesses; missing oracle witnesses at gap 10 are not certified infeasibility results.

The fee-free, unit-cost on-path control is also consequential: `opportunistic_1` succeeds at spacings 1 through 10 and fails at 11 and 12. Predictable food spacing alone therefore does not establish a need for explicit anticipation. In the richer fixtures, the informative mechanisms are the interaction of resource uncertainty, route commitment, cost learning and the timing of control return.

Geometry and terrain labels are supplied in v0.15. The evolving environment model concerns food, while the self model learns a declared deterministic cost law. A fixed decision fee tests affordability; no pure inference latency or world evolution during deliberation was measured. These results support the implemented toy mechanisms and the selected local batch effect. They leave general reliability, probability calibration, physiological interpretation and actual temporal outrunning unestablished.

## Reproduce

From the project root:

```bash
python -m studies.navigation_v015 verify
python scripts/probe_navigation_v015_batch.py
```

The second command regenerates only the posthoc JSON. It checks all four original replays, all frozen source hashes, the 36 matched deterministic baseline results, preservation of the original session files, exact prefix reconstruction, and each counterfactual branch. It never invokes a live controller.
