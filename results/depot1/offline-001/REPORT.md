# Depot-1 offline comparison

Four-quarter open-loop decisions, 6,561 feasible plans, 64 tuning futures and 1024 common heldout scoring futures per setting. No paid calls or network access.

The two engineered searches exhaust the finite tuning sample. They are **sample-average best found**, not exact expected-cost oracles. A heldout comparator may beat the full-knowledge selection. Historical programmes use fixed imperfect policies, independent of future outcomes. Packet-only fitting receives only public evidence, with an acknowledged advantage from knowing the functional family.

| Packet | Plan source | Mean cost (USD) | Paired gap to full knowledge, 95% CI (USD) | Delay hours | Terminal maintenance / repair hours |
|---|---|---:|---:|---:|---:|
| D101 | full_knowledge_best_found | 11,652 | 0 [0, 0] | 67.0 | 0.8 / 0.5 |
| D101 | packet_only_best_found | 11,652 | 0 [0, 0] | 67.0 | 0.8 / 0.5 |
| D101 | current_fallback | 16,041 | 4,389 [4,366, 4,412] | 49.1 | 11.6 / 0.4 |
| D101 | simple_capacity_reserve | 11,652 | 0 [0, 0] | 67.0 | 0.8 / 0.5 |
| D101 | averages_only_best_found | 11,652 | 0 [0, 0] | 67.0 | 0.8 / 0.5 |
| D101 | one_quarter_lookahead | 11,652 | 0 [0, 0] | 67.0 | 0.8 / 0.5 |
| D101 | tuned_constant_plan | 11,652 | 0 [0, 0] | 67.0 | 0.8 / 0.5 |
| D207 | full_knowledge_best_found | 25,477 | 0 [0, 0] | 269.2 | 5.8 / 3.3 |
| D207 | packet_only_best_found | 25,477 | 0 [0, 0] | 269.2 | 5.8 / 3.3 |
| D207 | current_fallback | 32,792 | 7,315 [6,972, 7,659] | 428.0 | 35.3 / 7.3 |
| D207 | simple_capacity_reserve | 27,543 | 2,067 [1,785, 2,348] | 383.2 | 13.5 / 5.6 |
| D207 | averages_only_best_found | 31,161 | 5,684 [5,195, 6,174] | 485.3 | 22.1 / 9.3 |
| D207 | one_quarter_lookahead | 37,792 | 12,315 [12,016, 12,613] | 456.0 | 51.9 / 8.1 |
| D207 | tuned_constant_plan | 25,477 | 0 [0, 0] | 269.2 | 5.8 / 3.3 |
| D319 | full_knowledge_best_found | 20,858 | 0 [0, 0] | 145.4 | 2.9 / 1.5 |
| D319 | packet_only_best_found | 20,858 | 0 [0, 0] | 145.4 | 2.9 / 1.5 |
| D319 | current_fallback | 34,278 | 13,420 [12,972, 13,867] | 425.2 | 42.6 / 9.7 |
| D319 | simple_capacity_reserve | 24,382 | 3,523 [3,166, 3,881] | 277.1 | 15.4 / 4.7 |
| D319 | averages_only_best_found | 29,465 | 8,607 [8,020, 9,194] | 392.7 | 27.8 / 10.9 |
| D319 | one_quarter_lookahead | 32,676 | 11,818 [11,584, 12,052] | 334.7 | 43.7 / 6.5 |
| D319 | tuned_constant_plan | 20,858 | 0 [0, 0] | 145.4 | 2.9 / 1.5 |

Dollar effects are interpreted against one additional quarterly cover step: 12 technician-hours, costing $780. Waiting costs $30 per operating-window hour; unfinished maintenance costs $110 per hour at year end. These are synthetic accounts, not real-world prices. There is no universal percentage threshold and every setting and baseline is retained.

In this retained run, the packet-fitted best constant plan exactly matches the full four-quarter search in all three settings. Thus the result does not establish value from searching a time-varying annual plan. The stochastic dynamics inform constant cover selection, but the difficult settings also admit a simple maximum-cover, zero-deferral rule. This does not establish headroom for searching a varying annual plan, or evidence that complex quarterly planning is needed. A separately approved three-run development pricing probe could test whether direct LLM reasoning selects these fixed policies; this offline result is not a new approval gate. The easy setting tests whether richer calculation changes a cheap, obvious plan. The difficult settings combine arrival/service variation, one shared technician, and maintenance-induced corrective work. These are designed synthetic settings, not sampled operations or transfer evidence.

The world is a continuous-time event/calendar queue coupled to quarterly maintenance stock. At each weekly opening old repairs precede a booked maintenance block; new arrivals wait behind that block and use the same technician. The independent reference services individual FIFO jobs over explicit intervals; it does not call the vector calendar or stock recurrence. No DEVS or PythonPDEVS claim is made.

Normal-approximation 95% intervals across independent heldout futures; paired differences use the same future for all plans. Intervals are Monte Carlo uncertainty conditional on fitted models and selections, not model-fit or optimality bounds.

Limits: only six historical programmes; completed-only duration fitting can censor long unfinished repairs; model-fit uncertainty is not propagated; the packet-only planner is engineered with family knowledge; plans cannot adapt after the first quarter; the annual terminal charges and booking policy are assumptions. More trials or a richer search can change selected plans. No setting or scoring seed was selected after seeing its comparison outcome.

Elapsed offline calculation: 59.34 seconds. Artifacts: `comparison.csv`, `comparison_PRIVATE.json`, `packet_manifest.json`, `packets/*.json`, and common-future arrays in `*_heldout_PRIVATE.npz`.
