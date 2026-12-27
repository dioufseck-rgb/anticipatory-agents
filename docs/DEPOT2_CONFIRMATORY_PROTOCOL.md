# Matched-safeguard Depot-2 confirmatory protocol

This prospectively specified offline study asks whether the previously selected planner improves operating cost over a tuned reactive rule after giving all policies the same catch-up safeguard and matched initial evidence and estimation procedure. It follows a posthoc guard ablation and therefore confirms the resulting comparison on new seeds; it does not retroactively convert the earlier study into confirmation. There are no provider calls, paid calls, or live stages.

## Frozen scope and information boundary

The six numerical modules in `studies/depot2_rebuild` are inherited without changes from the published reconstruction. New orchestration resides in `studies/depot2_confirmatory`. Native PythonPDEVS transitions remain the operating world; the independent fast transition is used only for forecasting and synthetic tuning. Native and independent transition correspondence was checked in the reconstruction and is checked on qualification data again. The planner setting remains 128 futures, eight-week horizon, rule continuation, and the existing terminal charge. There is no new planner-budget search.

Controllers receive only a public current snapshot and delivered weekly records. Evaluator labels, condition, onset, native seed, future outcomes, and the true law are never controller arguments. The evaluator retains full states and laws for reproducibility; their presence in artifacts is not access by the controller. The common initial estimate is fitted to the same 208 historical public records already collected in prepare-002. These records are reused once, not collected again. The estimator's fixed structural defaults are inherited assumptions, not fitted hidden-law values.

All seven arms use the same safeguard: if unfinished preventive-maintenance work exists at the opening boundary, set the proposed quota to four while preserving proposed hours. Proposed actions must first belong to the physical nine-action set. This safeguard is active in actual decisions, every planner candidate and continuation, and every synthetic rule-tuning step.

| Arm | Coefficients or action | Estimate during episode |
|---|---|---|
| fixed | Guarded nine-action native-trial winner | No fitted estimate needed |
| rule_real_frozen | Guarded 18-rule native-trial winner | Initial estimate frozen |
| rule_real_refit | Same native-trial winner, coefficients fixed | Scheduled common refit |
| rule_model_frozen | Guarded 18-rule initial synthetic winner | Initial estimate frozen |
| rule_model_refit | Initial synthetic winner, then synthetic retuning after model changes | Scheduled common refit |
| planner_frozen | 128/H8 planner; native-trial winner as continuation | Initial estimate frozen |
| planner_refit | Same planner and fixed continuation coefficients | Scheduled common refit |

The refit procedure runs after every eight delivered records, using at most the last 16 records with eight weeks of prior weight on the common initial fit. Each policy subsequently receives its own operating observations, so later fitted values can differ. The experiment matches the starting information, estimator, and schedule rather than claiming identical later models. All estimator versions and update events are retained. Unfamiliar-category events are logged; they do not create a different estimation schedule. Model-rule coefficient retuning is an additional adaptation and makes the model-rule comparisons secondary.

## Preparation and experience

The native preparation evaluates the existing nine fixed actions and 18 rule-coefficient candidates, with the safeguard active, over four independent 104-week no-change seeds for every candidate. There is no cost-based pruning. A candidate is eligible only if all four paths complete successfully. Select the lowest mean cost, breaking ties by the inherited listed grid order. All attempted candidates, complete paths, truncated paths, and their costs or lower bounds remain archived. If no candidate is eligible, retain the receipt and stop preparation.

The initial model-rule preparation uses the same 18 candidates with four independent 104-week synthetic paths under the common fitted model. It has no access to native tuning scores. It uses the same complete-path eligibility and tie-breaking rule. On each scheduled refit that changes the model, the refitting model-rule retunes on two synthetic 26-week paths from its current public state before the next decision. It does not tune after the last observation if there will be no next decision. A failed entire search is retained before the episode stops; there is no hidden fallback or omitted search cost.

| Purpose | Seed pool |
|---|---|
| Native guarded tuning | 1120000–1120003 |
| Initial synthetic tuning | 1130000–1130003 |
| Fresh native evaluation | 1140000–1140031 |
| Planner synthetic futures | 1150000–1150127 |
| Online model-rule retuning | 1160000–1160001 |
| Qualification only | 1170000 onward |
| Deterministic inference resampling | 1180000 |

These pools were selected before fresh outcomes and checked against the existing source, tests, and study documents for collisions. The planner also inherits the earlier research selection expenditure: 49,920 native development weeks and 88,940,424 forecast weeks. Those are disclosed separately, not rerun or counted as free experience. A planner using the real-trial tuned continuation requires the rule's native tuning experience. The model-tuned rule requires no native rule-tuning scores. The fixed policy needs no model fit, although the common history is available. The preparation ledger separates reused history, new native tuning, synthetic tuning, and inherited research selection. Evaluation records add each arm's native observations, online synthetic tuning, planner forecasts, and elapsed wall and CPU time.

## Evaluation and prospective freeze

Evaluate all seven arms for 104 weeks on every combination of 32 fresh native seeds and five conditions: no_change, workload, capacity, failure, and new_type. This gives 1,120 attempted episodes. The inherited evaluator changes its law at week 48 for the four changed conditions. Clearance is excluded. The same seed is paired across arms and conditions, so the analysis unit is the seed, not each of its five conditions. Execution uses four worker processes with one episode per submitted task.

Before tuning begins, save the preparation plan, source snapshot and hashes, and a hash and copy of the 208-record history. Before evaluation begins, freeze the numerical source hashes, selected actions and coefficients, preparation and history hashes, this protocol, all seed pools and analysis rules. Save UTC creation times and runtime package versions. Evaluation verifies this freeze before execution and after completion. Changing a numerical source or an input invalidates the freeze and requires a new declared run, not an overwrite.

Qualification and unit checks use only the separate 1170000 pool or synthetic test fixtures. Qualification is not a selection criterion. No evaluation output is used to change budgets, coefficients, estimation rules, seeds, comparison families, or the analysis method.

## Outcomes, failures, and inference

The outcome is total accrued operating cost over 104 weeks. Lower is better; contrast signs are planner minus rule. Preserve labor, delay, and incident components, ending jobs/work, full trajectory frames, native weeks, model updates, tuning receipts, and synthetic computation. Hard boundaries are 2,000 open jobs and 1,200 seconds per episode, checked at weekly boundaries. Runtime includes decisions, estimator updates, and trace writing. A resource or controller failure retains its completed native prefix. A native transition completed before an observer error is counted and archived. A truncated cost is a lower bound on 104-week cost; a failure marked after all 104 weeks has a complete cost, although it is not a successfully completed episode.

An infrastructure worker exception first recovers any complete episode result. Otherwise it recovers consecutive valid trajectory frames, preserves the original interrupted archive, and reports unarchived transitions, computation, and time as unknown. Recovered counts and costs are evidence lower bounds. An incomplete compute receipt blocks final summary and inference; it is never converted into an ordinary zero-cost observation. Incremental attempt ledgers and an infrastructure failure receipt retain the attempted work. No evaluation episode is silently retried.

Two contrasts are primary: planner_frozen minus rule_real_frozen and planner_refit minus rule_real_refit. For each contrast, first average the five condition differences equally within a seed. Include a seed in that contrast only when both arms successfully complete all five conditions. Then report the mean across eligible paired seeds and a deterministic percentile bootstrap interval from 10,000 resamples of those seed-level means. Each primary interval is 97.5% two-sided, giving a nominal Bonferroni 95% family level across the two declared contrasts. This is an approximate bootstrap procedure, not a finite-sample guarantee. Report the included seed IDs and count, omitted count, and paired values. There is no effect-magnitude gate.

The equal condition weights define a deliberate stress-test mixture, not estimated deployment frequencies. Missing-pair inference is conditional on successful completion of both policies and can be selective. Therefore all-attempt accrued-cost/lower-bound means, failure counts, truncated counts, and native and synthetic workload are reported alongside primary intervals. All condition-specific contrasts and model-rule versus real-rule contrasts are secondary/exploratory, with 95% paired-seed bootstrap intervals and no multiplicity correction. There is no oracle comparator in this confirmatory run.

Results concern this reconstructed depot and fixed test mixture. They cannot establish general model adequacy, portability to other simulators, or a benefit from autonomous model repair. The separately frozen blind adequacy/repair work addresses a later research question.

## Commands

Run from the repository root, using new, previously nonexistent output directories:

```sh
python -m studies.depot2_confirmatory.experiment prepare --out results/depot2-confirmatory/prepare-001
python -m studies.depot2_confirmatory.experiment freeze --prepared results/depot2-confirmatory/prepare-001 --out results/depot2-confirmatory/freeze-001
python -m studies.depot2_confirmatory.experiment evaluate --prepared results/depot2-confirmatory/prepare-001 --frozen results/depot2-confirmatory/freeze-001 --out results/depot2-confirmatory/evaluation-001 --workers 4
```
