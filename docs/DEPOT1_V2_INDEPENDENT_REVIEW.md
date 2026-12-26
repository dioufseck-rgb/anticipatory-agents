# Depot-1 v2 independent review

25 December 2026. Offline review by a separate agent from the world and interface implementers. No paid calls, credential reads or provider journals were used. This is a code-and-arithmetic review, not an independent empirical replication and not evidence of live LLM capability.

## Preservation and diagnosis

All 96 original files in `results/DEPOT0_DEPOT1_PRESERVATION_20261225.json` matched their recorded SHA-256 values when independently checked. No Depot-0 or Depot-1 provider journals or `approval.json` files were tracked. The originals were not edited during this review.

The original native arguments, accepted receipts and scored plans agreed. The two current-plan submissions were not evaluator fallbacks. Their explanations contradicted the submitted values. The source schema put the plan first, but both retained argument strings placed the public explanation before the plan. Schema order therefore does not establish a causal explanation. The evidence packet prominently contained the current plan; copying or anchoring is plausible, not demonstrated. The diagnosis is documented separately in `DEPOT1_V2_SUBMISSION_DIAGNOSIS.md`.

## Interface checks

Reviewed `studies/depot1_v2/interface.py`, its native adapter dependency, the scripted qualifier and interface tests. Independently ran all 22 interface tests successfully, including a real isolated Python worker and an SDK-shaped recording client. Also inspected the twelve completed packet-by-arm cycle artifacts: packet hashes matched, initial and reviewed plans were retained, and each echo contained only the submitted plan and the neutral request.

The schema places a brief public rationale before plan fields. It requests no private chain of thought. No current-plan defaults or sample answers appear in the schema. Legitimate authorized actions remain available even when they coincide with the current plan.

The first valid submission remains provisional. A separate turn echoes only that plan and asks for confirmation or correction. It provides no costs, scores, consistency judgment, new evidence or recommended action. The controller blocks same-response premature confirmation and Python after submission. Both the initial and reviewed versions are retained. A failed confirmation leaves no valid final plan; the operational fallback belongs to the scorer and must remain separately identified.

The tests exercise all three arms, strict types and duplicate keys, annual overtime validation, malformed calls, one shared schema-only retry, multiple calls per response, code errors, timeouts, generation limits, budget/provider failures, separate public output items and omission of private reasoning content. Confirmation and correction consume the same cumulative run limits in every arm. The seven-generation configuration is explicitly matched in the offline journal factory. Live backends are rejected by the revision's controller.

These checks establish interface behavior under scripted responses. They do not establish that confirmation will repair the observed live inconsistencies. The added generation also has a future token/time cost that has not been measured live.

## World and policy checks

The new world is a finite quarterly workload-stock model. It is explicitly **not** the previous continuous event queue and is **not DEVS**. Exact claims apply only to this declared finite law and action set.

The adaptive policy receives the quarter, opening repair work, opening overdue maintenance and remaining annual overtime. It does not receive the current-quarter shock or any future random draws. Under the specified independent quarterly law these observed stocks are sufficient for the dynamic program. All comparator classes have the same legal staffing and deferral choices and annual overtime limit.

Independent checks performed during review:

- 2,000 randomly selected legal state/action/shock transitions matched the independently coded unit-by-unit resource ledger exactly. Repair work, maintenance work, productive capacity, overtime and cost-component conservation checks all passed.
- For all four settings, backward dynamic-programming values matched forward occupancy expectations exactly, and probability mass summed to one.
- 400 additional full-year paths agreed across scalar rollout, the unit-by-unit ledger and vector evaluation. Every path respected the overtime cap.
- Matched histories with altered future suffixes produced identical decisions before the histories diverged. The policy API also has no future-tape argument.
- Re-running exhaustive fixed-plan search for V202 and V203 independently reproduced costs of $12,294.161865 and $14,146.188721. Their quarterly staffing plans were respectively `(36, 48, 36, 60)` and `(36, 36, 60, 60)`, both with zero deferral throughout. There were 5,832 legal fixed quarterly plans per setting.
- All nine world/packet tests passed independently. Refitting each of the four frozen public packets and evaluating its adaptive policy in the hidden law reproduced the reported packet-adaptive costs exactly. The fitted parameters need not equal the true parameters for these costs to agree.

The corresponding full-law adaptive values were $12,090.703125 and $13,661.443359. Marginal adaptation saved $203.458740 and $484.745361 per modeled year. These are positive gains, not universal evidence of practical immateriality. Dividing by the three later-quarter reviews gives break-even ceilings of $67.82 and $161.58 per review before other adaptation costs. The significance depends on operating scale and review costs. Stopping for user review does not imply a universal percentage threshold.

These are improvements under the supplied expected-cost norm, not dominance on every outcome. In both nontrivial settings the adaptive reference buys fewer labor hours while increasing expected delay and terminal charges; its predictive cost standard deviation also rises. A service guarantee or risk-sensitive norm could select different policies. The reported operating components and uncertainty must accompany the mean savings.

## Corrections and limits

The first simple rule used an unweighted midpoint of the two duration values. Review flagged this because fitted probabilities and the deterministic control differ from one half. The implementer corrected the rule to use fitted probability-weighted mean ordinary and corrective work and recorded the development correction. No world parameters were changed to improve the headroom result.

The first actual-packet interface qualifier compared an integer-valued fixture against the public validator's normalized floating-point representation in the echo. That assertion failed even though the submitted decision completed correctly. The fixture was normalized before comparison, the initial failure was retained, and a regression test was added. Decision semantics were unchanged.

The packet-only comparator receives a researcher-supplied structural family. It fits numerical quantities from the public packet; it is not a demonstration that the structure can be discovered. Its fit audit exposes non-identifiability: under the inspected historical packet, multiple feedback-unit values explain the same observed corrective counts. Choosing one such value does not establish that the mechanism was recovered.

The simple load rule and quarter-myopic comparator are adaptive: they use current observed stocks and remaining overtime. The averages comparator commits a fixed plan. Consequently a simple adaptive rule can outperform the best fixed quarterly plan without contradicting the fixed-plan optimality claim. V203 exhibits this ordering. Comparator timing and information must be stated alongside the costs.

Within-quarter arrivals are aggregated. All jobs in a quarter share the sampled duration severity. Delay is an explicit open-work proxy, not measured individual queue waiting time. Corrective work depends on opening overdue maintenance even if some maintenance is performed during that quarter. Open-work records are treated as accurate. These assumptions must remain visible because the exact optimizer can be correct for a simplified world without establishing adequacy in an operating depot.

Finite-law expected values have no Monte Carlo sampling error. Predictive standard deviations describe operating variability, not confidence intervals for fitted parameters. Historical fitting uncertainty and structural misspecification are not eliminated by exact enumeration. The development settings and probes cannot serve as confirmatory evidence for the research claim.

No outstanding correctness blocker was found in the inspected implementation. The remaining limits are scientific scope, evidence sufficiency and unmeasured live behavior; they are not resolved by the passing offline tests.

The review detected that `offline.py` had been edited after its initially recorded run hash. The implementer reran the complete offline comparison after the final report edits. The final source-manifest hashes were independently verified and the checked numerical values were unchanged. This packaging issue is resolved.
