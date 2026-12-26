# Depot-1 v2 review

25 December 2026. Offline development evidence. No paid calls.

The redesigned depot rewards different staffing across quarters. Adapting after records arrive adds a smaller, positive gain. We stop after step 5 for review. This is not a universal percentage rejection: the gains could justify cheap automated revisions or matter at a larger operational scale. No continuing-study draft or live runs are started.

## Preservation and diagnosis

Commit `e3279a1` freezes hashes of 96 unchanged tracked Depot-0 and Depot-1 files. Earlier commits contain their code, packets, protocols, reports and audits. Provider journals, credentials and local approvals are excluded. The remaining twelve Depot-1 calls, Depot-0 pilot and E8 paid pilot are held.

Both current-plan submissions were actual native arguments, retained unchanged through scoring. They were not fallback substitutions. Their public explanations advocated different plans. No schema defaults or answer examples prescribed the current plan. Its early appearance as a complete object in the packet makes anchoring plausible, but unproven. Although the schema listed the plan first, both retained responses put the explanation first. Field order is therefore an intervention hypothesis, not an established cause.

The separate v2 interface puts a brief public rationale before the plan, then echoes the exact submission and requests one confirmation or correction without costs, hints or new evidence. Both versions remain recorded. A review cannot be bundled with the original submission; code cannot run after submission. All arms have the same limits, including review. This is tested offline, not evidence that live LLM behavior improves.

## Exact finite-world comparison

| Setting | Best constant | Best fixed quarterly | Best adaptive | Quarterly gain | Additional adaptive gain |
|---|---:|---:|---:|---:|---:|---:|
| Easy slack | $9,360.00 | $9,360.00 | $9,360.00 | $0.00 | $0.00 |
| Seasonal demand and absence | $13,531.76 | $12,294.16 | $12,090.70 | $1,237.60 | $203.46 |
| Variable demand and feedback | $14,868.77 | $14,146.19 | $13,661.44 | $722.58 | $484.75 |
| Deterministic seasonal control | $9,517.50 | $9,517.50 | $9,517.50 | $0.00 | $0.00 |

These references know the probability law but never future draws. They are computed diagnostics, not agents. The fixed seasonal plans use hours **36, 48, 36, 60** and **36, 36, 60, 60**, respectively, with no voluntary deferral. There are 5,832 feasible quarterly plans and six constant plans. Constant 60-hour cover is infeasible under the shared 24-hour annual overtime cap.

The adaptive policy sees opening repair work, overdue maintenance and remaining overtime before choosing; it cannot see the current quarter's shock. It is a branching policy, not one unconditional list. Changing only unobserved future outcomes leaves its current decision unchanged.

For example, in the seasonal case it enters quarter 2 with no overdue maintenance and all 24 overtime hours available. If observed repair backlog is zero, it books 36 hours; if six repair hours remain, it books 48. These branches have probabilities 93.75% and 6.25%. Future workload remains unknown in both branches. In the variable case, observed backlogs of zero and 18 hours also produce 36- and 48-hour choices.

## Evidence-based and simpler comparators

Packet-fitted constant, fixed and adaptive choices attain the same realized expected costs as the full-law counterparts on these packets. Their parameters differ from the truth, and some feedback parameters are ambiguous. This is robustness of selected choices within a supplied structural family, not proof that a model was learned or the hidden mechanism identified.

| Setting | Current fallback | Simple load rule, adaptive | Averages-based fixed plan | One-quarter policy, adaptive |
|---|---:|---:|---:|---:|
| Easy slack | $13,500.00 | $9,360.00 | $9,360.00 | $9,360.00 |
| Seasonal demand and absence | $16,356.07 | $12,733.74 | $12,639.91 | $12,588.82 |
| Variable demand and feedback | $19,248.30 | $14,127.91 | $14,856.32 | $14,947.54 |
| Deterministic seasonal control | $14,976.00 | $10,140.00 | $9,517.50 | $9,517.50 |

The simple rule slightly beats the best fixed quarterly plan in the variable setting because it can react to new backlogs. It belongs to a different information class. Averages and the one-quarter policy tie the optimum in the easy and deterministic controls. The current fallback is suboptimal in all four settings.

The mean-optimal adaptive policies mainly save labor while accepting more terminal repair cost. Seasonal adaptation saves $746.48 in labor but adds about $173.11 in delay and $371.60 in terminal charges, partly offset by lower maintenance charges. Variable-case adaptation saves $975 in labor but adds about $493.59 in terminal charges. Predictive total-cost standard deviation rises from $1,287 to $1,623 and from $3,036 to $3,109, respectively. These are risk-neutral cost gains, not across-the-board service improvements.

All best fixed plans defer no maintenance. Adaptive deferral occurs only in quarter 4 of the variable setting, on 19.53% of paths. A separate exact restriction to zero voluntary deferral costs $0 in the seasonal case and only $1.27 in the variable case. Staffing allocation carries almost all the adaptive gain. The maintenance-choice dimension remains economically weak in this design; we report it rather than silently retune the world.

## Business interpretation and review point

One additional quarterly staffing tier costs 12 hours at $65, or $780. Planning different quarterly cover at the outset is worth 1.59 such increments in the seasonal case and 0.93 in the variable case. Those savings must not be attributed to later adaptation.

The additional adaptation gains allow at most **$67.82** and **$161.58 per in-year revision**, respectively, across three revisions after the initial plan. This is the break-even allowance for incremental review, API, implementation and operating costs; model construction and maintenance failures still need accounting. The equivalent allocation across four planning sessions would be $50.86 and $121.19, although the initial session is needed by the fixed-plan comparator too.

The gains are 1.65% and 3.43% of fixed quarterly costs. Neither percentage is a rejection threshold. Cheap automated revisions might justify either gain. Human review costs and live model-building costs have not been measured here. Scaling synthetic dollars to a real fleet without recalibration would be unjustified. We pause for the principal to judge this exposure before the continuing-study draft.

## World and evidence limits

The world combines seasonal demand, a known paid staff absence, maintenance falling due and a shared annual overtime budget. A single technician pool serves opening repairs, booked maintenance, then incoming repairs. Unfinished work carries; overdue maintenance creates possible corrective work. Paid absence reduces productive capacity without reducing wages.

This is a **new finite quarterly workload-stock model**, not the old continuous-time queue and not a DEVS implementation. Its delay charge is an inventory convention, not individual-job waiting time. Jobs share repair-work severity within a quarter; corrective incidence uses a common quarterly shock. Those correlations are synthetic. Exact results concern this stated law and action classes only. They do not show that within-quarter queue timing is unimportant.

Exact finite-law expectations have no Monte Carlo error. Predictive variability across operating outcomes and uncertainty from fitting historical records are different quantities. The offline package reports predictive standard deviations, cost components and packet-fitted comparisons. Its fitted reference has a researcher-supplied structural-family advantage; it is not evidence of model construction by an LLM.

The research claim remains open: these checks do not establish that a strong LLM cannot choose the plans directly, that executable models help it, or that the constitution improves its choices. Detection of unannounced change and model repair are not tested here. The easy and deterministic ties remain negative controls.

## Supporting files

Validation completed: **84 combined regression tests**, **12 actual-packet scripted native/isolated-worker cycles**, 640 independent world-transition checks, 160 scalar/vector path checks and backward/forward agreement for all four policies. A separate reviewer also ran additional conservation and nonanticipativity checks. All 96 original files, four final source hashes and four packet hashes verify. The first qualifier attempt's fixture-format error is retained and documented; it did not alter a decision. No paid calls occurred.

- `docs/DEPOT1_V2_PROTOCOL.md`: scope, comparison definitions and review condition.
- `docs/DEPOT1_V2_INTERFACE.md`: submission/review contract and limits.
- `docs/DEPOT1_V2_SUBMISSION_DIAGNOSIS.md`: inspection completed before implementation.
- `docs/DEPOT1_V2_INDEPENDENT_REVIEW.md`: independent audit and limitations.
- `studies/depot1_v2/`: isolated new implementation.
- `results/depot1-v2/offline-001/`: comparisons, example packets and reproduction data.
- `results/depot1-v2/packet-interface-002/summary.json`: actual-packet scripted cycles; not live-agent evidence.
