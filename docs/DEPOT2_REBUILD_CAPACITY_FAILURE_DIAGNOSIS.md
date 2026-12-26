# Capacity seed 56000: preventive deferral feedback

26 December 2026. Read-only, post-evaluation diagnostic of retained trajectories. No numerical source changes, new operating simulations, policy selection or provider calls. All week indices below are zero-based: week 48 is the 49th operating week.

## Finding

The four rule failures are consistent with the declared policy and world dynamics. Repair backlog keeps the rule's preventive quota at zero; unfinished preventive jobs then generate corrective work, which keeps the backlog above the deferral threshold. The agent books the maximum 48 hours but spends them on repair/corrective work while preventive jobs accumulate. No service, accounting or incident-stream discrepancy was found in these paths.

This is a policy-family instability in this realized synthetic stream. It is not evidence that every backlog rule is unstable, that a planner is necessary, or that model repair cannot help under a different policy family. The fixed policy completes the same disturbance stream.

## Where the paths separate

Actions differ as early as week 0, and physical outcomes first differ from fixed in week 1 for the real-trial rule/refitted rule and week 12 for the model-tuned rules. However, all five arms have reconverged to the same physical state at the opening of week 48, immediately before the capacity reduction is applied. They have no preventive backlog and approximately 5.1 remaining repair-work units. Accrued past cost differs and is excluded from this physical-state comparison.

From that common state, fixed chooses `(48, 4)`, the once-tuned real-trial rule chooses `(32, 2)`, and the other three rule arms choose `(40, 2)`. The smaller schedules leave approximately 32.0 or 30.0 nonpreventive work units, versus 25.1 for fixed. At week 49 all rule arms select `(48, 0)`; fixed continues `(48, 4)` despite its own repair backlog being above 16 units.

Every rule arm keeps `(48, 0)` for all 48 subsequent observed weeks, indices 49–96. Opening nonpreventive work never falls below 19.05 units for the real-trial rule or 17.05 for the other rules. Their initial deferral threshold is 16. Re-estimating rates changes capacity requirements but cannot increase hours beyond 48 or override the zero-quota condition. The model-retuned arm later changes coefficients, yet its recorded actions remain identical to the frozen model-rule arm throughout this seed.

For the once-tuned real-trial rule:

| Week | Opening PM jobs | Opening non-PM work | Action | Incidents that week | Ending PM jobs |
|---:|---:|---:|---|---:|---:|
| 49 | 0 | 32.0 | 48 hours, quota 0 | 0 | 2 |
| 50 | 2 | 24.0 | 48 hours, quota 0 | 0 | 4 |
| 51 | 4 | 44.4 | 48 hours, quota 0 | 0 | 6 |
| 52 | 6 | 19.1 | 48 hours, quota 0 | 6 | 8 |
| 58 | 18 | 76.8 | 48 hours, quota 0 | 14 | 20 |
| 80 | 62 | 2,899.4 | 48 hours, quota 0 | 57 | 64 |
| 96 | 94 | 7,352.4 | 48 hours, quota 0 | 91 | 96 |

First post-change incidents appear in week 52 in all four rule arms. None of the preventive jobs released from week 49 onward is started. The world admits two more preventive jobs every week and allows at most one incident per unfinished preventive job in each week. Repeated incidents across different weeks are explicitly permitted by the declared law; they are not duplicate events within a week.

## Outcomes and audit

| Arm | Completed weeks | Accrued cost or lower bound | End jobs | Recorded incidents |
|---|---:|---:|---:|---:|
| Fixed | 104 | $547,686.66 | 1 | 0 |
| Real-trial rule | 97 | At least $57,013,654.83 | 2,021 | 2,125 |
| Refitted rule | 97 | At least $56,968,875.71 | 2,020 | 2,125 |
| Model-tuned, frozen | 97 | At least $56,964,319.87 | 2,020 | 2,124 |
| Model-tuned, repaired | 97 | At least $56,964,319.87 | 2,020 | 2,124 |

The rule paths stop at the declared job-count cap after week 96. These are retained 97-week accrued-cost lower bounds, not fabricated 104-week outcomes. All four end with 96 preventive jobs and 113 ordinary repairs; the remaining 1,811 or 1,812 jobs are corrective work. Fixed completes 104 weeks without an incident.

All 492 saved weekly frames across these five arms passed the trajectory invariants. An additional direct calculation intersected every recorded ownership interval with booked shifts, recomputed delivered work using that week's productivity, and checked newly started preventive jobs against the quota. Busy-time totals matched exactly; maximum productive-work discrepancy was approximately 1.42e-14 units. All 8,498 incident records were checked against the eligible preventive source, its due/completion time, the declared daily hazard and its counter-keyed random mark. No missing, invented or repeated same-week incident was found. Random-mark and productivity generation use the shared generator, so this verifies its application to these paths rather than independent validation of that generator.

The common state at week 48 provides a precise local comparison. The archive explains the subsequent feedback through the implemented mechanisms, but it does not isolate how much of the final gap is caused by the first staffing choice, the quota rule, later model changes or their interaction. The separately labelled safeguard ablation is needed for a controlled intervention claim. Neither diagnosis may change the frozen primary results.
