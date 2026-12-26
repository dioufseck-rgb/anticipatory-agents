# Depot-1: three live reasoning-only pricing trials

25 December 2026. Development pricing and interface evidence. These are the three approved initial invocations, not the remaining twelve probe runs or the main comparison.

**All three native submissions were valid on their first attempt. The batch cost $0.7433375 and took 554.28 seconds of summed decision time. Two submitted plans, however, contradicted their public explanations.** Those plans remain the scored decisions. The batch establishes a price and exposes a semantic commitment problem; it is not a clean test of the LLM's ability to select a plan by reasoning alone.

## Execution

Model: `gpt-5.4-2026-03-05`, high reasoning, no code tool or constitution. Each invocation received its frozen public packet and the strict native `submit_plan` function. The model had no access to simulator source, fitted references, future scenarios or evaluator results. Output items were retained separately, with private reasoning contents omitted. Private scoring followed sealed commitment.

The original order was D319, D207, D101. The $5 per-decision and $15 total caps applied. Each run made one generation and one final function call. There were zero code calls, schema retries, replacement runs or unresolved usage reservations. No remaining probe or other pilot was launched.

## Decisions

Business costs are synthetic annual USD on 1,024 frozen common futures. The reference is the previously selected **packet-fitted best-found plan**, not an exact expected-cost optimum.

| Setting | Submitted hours Q1–Q4 | Deferral Q1–Q4 | Held-out mean cost | Reference | Paired excess cost, 95% MC interval | Excess | API cost | Seconds |
|---|---|---|---:|---:|---:|---:|---:|---:|
| D319: stronger feedback | 48,48,48,48 | .5,.5,.5,.5 | $34,278.04 | $20,858.44 | $13,419.60 [$12,972.20,$13,867.00] | 64.3% | $0.2918875 | 232.32 |
| D207: variable load | 60,48,48,60 | 0,0,0,0 | $26,324.83 | $25,476.84 | $847.99 [$697.34,$998.64] | 3.3% | $0.2522925 | 188.06 |
| D101: easy | 48,48,48,48 | .5,.5,.5,.5 | $16,040.89 | $11,652.06 | $4,388.82 [$4,366.10,$4,411.55] | 37.7% | $0.1991575 | 133.90 |

All three were accepted agent submissions. **None was a fallback**, including D319 and D101, which happened to equal the current plan. None matched the reference. The intervals measure Monte Carlo uncertainty conditional on these plans, not variation across LLM invocations or fitted-model uncertainty.

### D319: plan–explanation inconsistency

The public explanation advocates full technician cover and zero deferral, citing expensive repair waiting, unfinished repairs and terminal maintenance. Its native function arguments instead contain 48 hours and 50% deferral in every quarter.

The retained provider arguments, accepted receipt, decision artifact and scored plan agree. No controller replacement occurred. This is a schema-valid but internally inconsistent commitment. It must not be relabeled a format failure, repaired retrospectively, or used to infer a hidden intention. The actual policy costs about $13,420 more than the reference.

### D207: coherent choice with a measurable tradeoff error

The explanation and plan both specify 60 hours in quarters one and four, 48 in the middle quarters, and zero deferral throughout. Its public rationale protects the opening and year-end periods while saving labor in the middle quarters. It supplies no numerical marginal-benefit calculation.

Compared with 60 hours throughout, the submitted plan saves **$1,560 in labor**, but adds **$1,779.11 in repair delay**, **$172.97 in quarter-end maintenance charges**, and **$455.91 in terminal work charges**. The net additional cost is **$847.99**.

This is the clearest decision-quality observation because the explanation matches the committed action. It is still one invocation on one case, not a repeatable error-rate estimate or evidence that executable-model access would correct the choice.

### D101: the explanation specifies the reference plan, but the action differs

The public basis explicitly states: “36 technician hours and 0.0 maintenance deferral in each quarter.” Its consequence statement also compares that choice with the current 48-hour, 50%-deferral programme. The native arguments nevertheless submit the current programme unchanged.

The prose-specified plan is the frozen reference for this easy setting. It cannot replace the submitted plan retrospectively. The actual commitment is about $4,389 more expensive. This does **not** establish that the easy case exceeded the model's reasoning ability; the observable problem is disagreement between two public outputs.

## Interpretation

Strict native calls resolved the observed JSON-contract problem in these three submissions: no answer was lost to malformed JSON or missing type fields. They did not ensure agreement between the business explanation and executable commitment.

The offline finding remains: searching among nine constant policies matched the 6,561-plan search in all three settings. These live observations do not establish a need for complex quarterly planning. D207 shows one coherent 3.3% shortfall; the two larger shortfalls are entangled with commitment inconsistencies and should not be reported as pure numerical-planning failures.

This is relevant to the propose → derive → evaluate → select → commit decomposition. A further diagnosis should separate the quality of an expressed choice from its faithful commitment. It must use a new frozen version, retain these original outcomes, and avoid evaluator feedback or inference about private reasoning. Executable-model access cannot be assumed to fix this discrepancy.

There was no model-building arm, code-tool interaction, constitution comparison or maintenance episode. No model-use or model-construction benefit is established.

## Accounting and next decision

Provider usage totals **43,175 input tokens, 42,360 output tokens and zero cached input tokens**. The usage-derived cost is **$0.7433375**, including reasoning-token output charges. This is not an invoice reconciliation. Decision time totals **9 minutes 14 seconds**, including provider and polling time rather than isolated reasoning compute.

If the remaining twelve invocations behaved similarly, linear extrapolation gives **about $2.97 and 37 minutes additional**, or **$3.72 and 46 minutes for all fifteen inclusive**. One invocation per setting is a weak estimate; different generation lengths or retries can change both. The prospective ceilings remain $60 additional/$75 inclusive, but no remaining invocation is approved or launched here.

Recommendation: examine commitment consistency before twelve more identical invocations. The price is modest; the measurement currently mixes choice quality with action/explanation disagreement. Alternatively, an explicitly approved unchanged continuation could measure how often the discrepancy recurs. Neither action is taken automatically.

## Audit

`audit_live.py` reconciles scope, frozen hashes, usage pricing, tool restrictions, scores and failure accounting without API calls. All eleven checks in `audit.json` pass. An independent assistant review replayed all 1,024 futures per case through the scalar reference and reproduced the scores. It also verified unchanged native argument strings across retained provider and decision artifacts. This was unblinded development auditing.

Raw HTTP/SDK objects were deliberately not retained; the audit uses retained provider function arguments and the normalization/controller code path, not a separate raw-wire capture. Provider journals remain local and excluded from Git. The credential was used in process memory and is absent from experiment artifacts. Frozen sources, packets, prompts, scoring seeds and accepted decisions remained unchanged during the batch.
