# Depot-1 v2: quarterly planning and neutral confirmation

25 December 2026. Offline development revision. No paid calls are authorized.

## Purpose and evidence boundary

The three original Depot-1 pricing calls exposed two accepted plan–explanation inconsistencies. The original world also admitted a best constant plan equal to its best four-quarter plan in all three tested settings. This revision addresses the interface and tests whether a manager-recognizable quarterly planning problem actually has value from changing and adapting the plan.

Original Depot-0 and Depot-1 files are preserved unchanged by the manifest in `results/DEPOT0_DEPOT1_PRESERVATION_20261225.json`. New code and results live separately in `studies/depot1_v2` and `results/depot1-v2`. Original pricing evidence is not a trial of this revision. The remaining twelve original probe runs, Depot-0 pilot and E8 paid pilot remain held.

The central research claim remains untested: an agent recognizes what it needs to foresee, constructs and uses an adequate representation, and maintains it as operating conditions change. Offline computed policies are reference comparators, not LLM agents and not evidence that an agent can build a model.

## Common interface intervention

All three future arms—reasoning only, reasoning with code, reasoning with code and constitution—use the same strict native decision schema and confirmation exchange.

- A `reasoning` field contains a short public rationale for the manager and precedes plan fields. It must not solicit private chain of thought.
- No current-plan values are supplied as defaults or sample answers. Authorized actions remain authorized, including values that happen to be in the current plan.
- On the first valid submission, the controller returns exactly that plan and asks once for confirmation or correction. It supplies no costs, scores, predictions, consistency judgments or suggested replacement.
- Confirmation does not run code or reveal new operating evidence. Both versions are retained, as are every output item, tool receipt, error and bounded schema retry. A confirmation failure is reported separately from the quality of a valid final plan; the operational fallback remains the current plan.
- The confirmation exchange consumes tokens, time and the same total budget for every arm. No extra analysis budget is awarded to the treatment arm. Interface qualification is scripted and offline; it does not establish that live responses will improve.

The existing isolated Python worker supplies only the public packet and the agent's own files. Repository, hidden world, evaluator, future random draws, credentials and network are unavailable. No new live-run entry point or authorization is introduced by this revision.

## Offline comparison definitions

**Constant:** the same staffing and deferral choices in all four quarters, subject to the same annual authority constraints.

**Fixed quarterly:** four potentially different choices committed before the first quarter. Later outcomes cannot change them.

**Adaptive:** the first action is chosen with the same initial information. Later actions may depend on completed-quarter operating records, current open work and remaining overtime authority. They cannot depend on future outcomes. This is a policy rather than a single unconditional four-quarter list.

The comparisons must state their information advantage. A full-law optimum knows the hidden probability law but not future draws. A packet-based fitted comparator knows only public records and the stated structural family; that family is a supplied advantage, not learned modeling skill. Their results are reported separately. The original current plan, a simple operational rule, an averages-based plan and a one-quarter lookahead policy remain useful controls.

An exact claim is allowed only for the explicitly enumerated finite law and declared action/policy class. Sample-average searches or restricted policy searches must instead say best found. Any uncertainty interval must identify its source: future operating randomness, parameter fitting or Monte Carlo error. An exact finite-law expected cost has no Monte Carlo error, but still has synthetic-world and structural limitations.

## Business interpretation and stop condition

Report both the dollar cost and the difference between the best constant, fixed quarterly and adaptive comparators. Separate the gain from a varying seasonal plan from the additional gain of adaptation. Show labor, delayed/open work and terminal work costs; make the economic unit explicit.

There is no universal percentage gate. Compare the gain with recognizable operating expenditures and the prospective cost of reviewing/revising the plan. Report a break-even review cost where useful. A small percentage may still be valuable in a larger operation; synthetic depot dollars do not establish value at that scale.

If adaptation offers little practical value at the stated scale, stop after the offline report for user review. Do not proceed to the continuing-study draft automatically. If material headroom exists, a separate draft may define quarterly decisions with one unannounced change, without running it. Neither outcome authorizes paid calls.

## Required checks

1. Frozen-original hashes unchanged; no credentials or provider journals committed.
2. Strict native cycles, malformed requests, code failures, timeout handling, multiple calls, one neutral confirmation/correction, and separate output retention.
3. Independent world-transition and reference-value checks, resource/work conservation and annual overtime enforcement.
4. Nonanticipativity: histories with the same observed state receive the same decision even when future draws differ.
5. Packet leakage checks and readable example operating packet, with no method hint or hidden evaluator answer.
6. All negative controls and baseline ties reported. No development setting or probe serves as confirmatory evidence for the research claim.

Implementation-specific settings, exact equations, frozen parameters, numerical results and any development corrections are recorded with the offline result package. A future live protocol needs fresh packets and explicit approval.
