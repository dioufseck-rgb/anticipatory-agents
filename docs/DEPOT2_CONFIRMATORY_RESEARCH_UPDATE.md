# Depot-2: matched safeguards and repair restraint

Research update · December 26, 2026 · completed offline confirmatory study and frozen engineering rehearsal

All operating trials are simulated in the reconstructed depot. This fresh-seed comparison tests planning after matching the catch-up safeguard and estimation procedure. It prospectively follows an earlier posthoc safety adjustment. A separate adequacy rehearsal checks whether a model change has sufficient evidence and decision relevance; it does not test an autonomous maintenance agent.

## Two primary comparisons

| Estimate | Planner minus rule: mean [97.5% interval] | Paired seeds |
| --- | --- | --- |
| Frozen | -6,829 [-10,223, -3,421] | 32 |
| Refitted | -8,299 [-11,712, -4,976] | 32 |

All costs cover 104 operating weeks; a negative difference favors planning. For the frozen estimate, the primary interval lies below zero and favors the planner in this specified stress mixture. For the refitted estimate, the primary interval lies below zero and favors the planner in this specified stress mixture. There is no prespecified magnitude threshold, and the result should be interpreted with its interval and the full condition breakdown.

Each primary effect first averages the five condition differences equally within a seed, then averages across eligible paired seeds. The analysis therefore has at most 32 independent seed units, not 160 independent condition cases. Deterministic percentile bootstrap intervals use 10,000 resamples. The two 97.5% intervals give a nominal Bonferroni family level of 95%; their coverage is approximate. Equal condition weights define this stress-test mixture and do not estimate deployment frequencies.

Both policies must finish every condition successfully for a seed to enter a primary contrast. The frozen comparison omits 0 seeds and the refitted comparison omits 0. Across all seven arms there are 0 failed and 0 truncated attempts. Complete-pair intervals can be selective when failures occur, so the all-attempt costs or bounds remain reported separately.

## What was held constant

Seven arms share one physical action family and a quota-four override whenever maintenance work is already open. The guard also applies inside every simulated forecast and rule-tuning path. Model-using arms start from the same fit to 208 reused public records. Refitting occurs every eight delivered weeks, using up to sixteen recent records and eight weeks of prior weight. Later estimates can differ because each policy produces its own observations.

The planner remains at 128 futures, an eight-week horizon, and a fixed operating-trial-tuned rule continuation. No new planner-budget search occurred. Neither condition labels, onset, native seeds, nor true laws are controller inputs. Source hashes, chosen coefficients, input records, seed pools, comparison families, and this analysis were frozen before evaluation.

A separate preparation audit replayed all 11,232 tuning weeks. The evaluation audit replayed 116,480 transitions from 1,120 episodes through the independent kernel, recomputed the summary, and checked continuity, costs, legal actions, safeguards, and the freeze. The maximum cost-component sum discrepancy was 5.82e-10. Shared random-tape construction and inherited model assumptions limit the independence of that cross-check; passing it establishes internal consistency, not external validity.

<!-- pagebreak -->

## Where the differences occur

| Condition | Frozen difference [95% interval] | Refitted difference [95% interval] |
| --- | --- | --- |
| Unchanged | -5,785 [-8,269, -3,461] | -6,367 [-8,930, -3,820] |
| More arrivals | -7,644 [-12,682, -2,649] | -11,828 [-16,903, -6,991] |
| Lower productivity | -8,094 [-15,234, -616] | -10,363 [-16,860, -3,546] |
| Changed failure law | -2,278 [-5,200, +485] | -2,745 [-6,038, +370] |
| New job type | -10,343 [-15,516, -5,241] | -10,195 [-15,691, -5,240] |

These exploratory 95% paired-seed intervals have no multiplicity adjustment. All five conditions were prespecified. Changes begin at week 48 in the evaluator; controllers receive public records. The breakdown shows whether the aggregate conceals differing responses to load, productivity, failure law, or job type.

![Primary and condition-specific planner cost differences](../results/depot2-confirmatory/figures/matched_safeguard_comparison.png)

Points show planner cost minus the operating-trial rule. The left panel gives the primary estimands; the right preserves all five conditions. Zero marks equal cost. Intervals describe sampling uncertainty within this reconstructed experiment.

The model-tuned rules provide a separate comparison of where coefficients come from. Initial model tuning uses only synthetic paths under the common fitted estimate and never receives native trial scores. Its refitting variant also retunes coefficients after the scheduled estimate changes; the operating-trial rule keeps its coefficients. Consequently, those comparisons combine model-based coefficient selection with a different adaptation opportunity and remain secondary. They cannot by themselves identify the isolated causal contribution of a better world model. Their complete condition-specific differences and exploratory 95% intervals are retained in the [compact numerical results](https://github.com/dioufseck-rgb/anticipatory-agents/blob/architecture/situated-agent/results/depot2-confirmatory/COMPACT_RESULTS.json).

The safeguard is an active part of the tested policy family. Its effect on exploration and hazard exposure is scientifically relevant: preventing aged maintenance can remove precisely the evidence needed to identify some failure mechanisms. A small cost difference under this guard does not imply equivalence in an unrestricted action family, and strong predictive disagreement need not imply that the safe action ranking changes.

<!-- pagebreak -->

## All arms and the cost of obtaining them

| Arm | Mean cost or bound | Ending work | Failures |
| --- | --- | --- | --- |
| Fixed guarded action | $500,316 | 13.1 | 0 |
| Operating-trial rule, frozen | $503,854 | 18.4 | 0 |
| Operating-trial rule, refitted | $494,845 | 16.6 | 0 |
| Model-tuned rule, frozen | $489,835 | 15.9 | 0 |
| Model-tuned rule, refitted | $488,083 | 15.7 | 0 |
| Planner, frozen | $497,025 | 18.3 | 0 |
| Planner, refitted | $486,545 | 16.6 | 0 |

Means give each of the 160 seed-condition cases equal weight. Ending work is the remaining service workload at the final retained boundary. If an attempt truncates, its accrued cost is a lower bound rather than a substitute estimate of full-horizon performance. The fixed baseline is retained even though it requires no fitted model.

The refitted model-tuned rule averaged $488,083, compared with $486,545 for the refitted planner: a descriptive gap of $1,538 (0.32%). No equivalence margin was tested. Evaluation CPU totals were 625.8 and 2,074.9 seconds respectively; initial tuning remains separate. This motivates a direct comparison of model-based rule design and repeated planning.

| Work category | Operating/native weeks | Synthetic/forecast weeks |
| --- | --- | --- |
| Reused public history | 208 (already collected) | 0 new |
| New guarded native tuning | 11,232 | 0 |
| Initial model-rule tuning | 0 | 7,488 |
| Fresh evaluation | 116,480 | 266,889,216 planner; 1,797,120 rule |
| Earlier planner-setting research | 49,920 | 88,940,424 |

Native preparation evaluated all nine guarded fixed actions and eighteen guarded rule candidates over four 104-week seeds each. All attempted paths were retained. The selected fixed action is (48, 4); the operating-trial coefficients are (0.9, 4.0, 16.0); the initial synthetic winner is (1.2, 0.0, 16.0). Selection required four successful paths and used the inherited grid order to resolve ties.

The planner inherits the native rule-tuning requirement because that tuned rule supplies its continuation. The model-tuned rule does not require those native scores. Both inherit supplied model structure and action semantics; the record count excludes the cost of discovering that structure. Shared history is counted once as reused evidence, and the earlier planner-setting search is separately disclosed as prior research expenditure. Online rule retuning, forecast transitions, and actual operating observations are different kinds of work, not interchangeable experience units. Additional confirmatory qualification executions used 563 native and 1,007 independent-kernel weeks; these are separate from the study rows above.

Preparation took 37.1 seconds and evaluation took 1,347.6 seconds wall time with four episode workers. Summed per-episode CPU time was 5,282.3 seconds; this differs from elapsed wall time under parallel execution. Timings depend on this execution environment. Computation is logged separately and is not priced into the operating-cost objective; these differences are not net economic payback estimates.



<!-- pagebreak -->

## Frozen repair rehearsal: two reasons to abstain

| Engineering fixture | Observed exposure/events | Disposition |
| --- | --- | --- |
| Guarded stationary null | 0 / 0 | Insufficient evidence |
| Deliberately aged maintenance | 351 / 220 | Defer: action irrelevant |

The adequacy protocol was separately frozen before its two engineering fixtures. A proposal is locked after twelve public records and evaluated on the next eight through preissued forecasts. The gate checks exposure and events, predictive improvement, semantic invariants, and guarded-action sensitivity. Realized downstream operating value is not a proposal-selection input.

In the guarded stationary fixture, validation records contained 0 hazard exposures and 0 events. The disposition was insufficient evidence, because this candidate changed the hazard law. Its improved aggregate forecast score could not substitute for missing hazard exposure; scalar-only proposals face a different gate. A known change in evaluator truth is not accepted as evidence available to a situated controller.

The deliberately aged maintenance challenge exposed 351 hazard opportunities and 220 events. The candidate improved held-out hazard log loss from 2.097 to 0.526 and passed 12 semantic-check weeks. Nevertheless, it did not change the selected guarded action in either of the 2 checked states. The gate deferred it as action irrelevant. That is an abstention finding, not evidence that admitting the repair improves operating outcomes.

The frozen rehearsal used 40 native operating weeks, 256 shadow forecast weeks, and 204 qualification/candidate weeks. Including its unfrozen development run, smoke checks, and implementation/review tests, the separate adequacy dispatch ledger records 2,438 native-kernel weeks. These engineering executions are kept separate from the confirmatory policy comparison. Both rehearsal artifacts passed their content-hash, continuity, source-freeze, and ledger audit.

## What the next offline step should resolve

The confirmatory study supports a scoped statement about these seven policies in the reconstructed depot and declared stress mixture. It does not establish general-purpose model adequacy, transfer to another simulator, or the value of model-generated repair. The challenge fixture is hand-authored and is not a naturally occurring guarded-policy trajectory. Blinding was checked at the public packet/broker boundary; provider isolation remains unimplemented, and public source reveals the representational family.

The next step is an offline calibration study for the adequacy gate on separate development streams: measure false admissions, evidence-shortage abstentions, action-irrelevance abstentions, detection delay, and computational cost. Prespecify acceptance criteria, include guarded null cases and observable alternatives, and keep the existing private evaluation pool untouched while calibration choices are made. After calibration, freeze any revised gate before a distinct efficacy test with a fixed control policy. The committed future pool has 96 cases; none was executed in this rehearsal. Provider integration and live efficacy testing remain future work.

All work summarized here was offline. There were zero paid or experimental model-provider calls. Full trajectories, source and input freezes, preparation candidates, failed-path receipts where applicable, and audit outputs are retained so the claims can be checked against the actual executions.
