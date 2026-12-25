# C2-WORKSHOP-0: clocks connected to the coupled workshop

25 December 2026. Offline development probe. **No LLM calls; API expenditure USD 0.**

The native two-machine workshop now runs while agent decisions are pending. The same supplied priority rule selects actions for all four clock policies. Planning stops at an unknown first-inspection outcome until the real completion report arrives. This tests clock integration and the declared timing heuristics, not LLM competence, model building or repair.

The report-driven zero-delay controller matched the original workshop on **12/12 cases**, including exact committed actions, action times and completion states. Every retained run passed independent checks of its physical trace, outcome-revelation timing, commitment continuity and norm.

## Mean attention-inclusive cost

Eight tuning cases select the periodic setting, then twelve distinct development cases compare the policies. Attention is charged on every decision, including action-receipt reactions and invalidated work. It uses synthetic operating-loss units, not dollars. The period appears in parentheses. All settings, failures and ties are retained.

| Notifications | Charge | Delay | Report-driven | Periodic (period) | Simple timer | Model timer |
|---|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 23.917 | 23.917 (4) | 23.917 | 23.917 |
| all | 0 | 0.5 | 42.083 | 38.333 (1) | 30.125 | 30.125 |
| all | 0 | 2 | 98.167 | 96.000 (2) | 80.167 | 79.750 |
| all | 0.1 | 0 | 26.933 | 27.150 (4) | 27.033 | 27.033 |
| all | 0.1 | 0.5 | 44.892 | 41.783 (1) | 33.225 | 33.183 |
| all | 0.1 | 2 | 100.142 | 97.983 (2) | 82.150 | 81.725 |
| all | 1 | 0 | 54.083 | 56.250 (4) | 55.083 | 55.083 |
| all | 1 | 0.5 | 70.167 | 71.042 (4) | 61.125 | 60.708 |
| all | 1 | 2 | 117.917 | 115.833 (2) | 100.000 | 99.500 |
| readiness_silent | 0 | 0 | 1586.167 | 23.917 (1) | 23.917 | 23.917 |
| readiness_silent | 0 | 0.5 | 1474.667 | 38.875 (1) | 30.125 | 30.125 |
| readiness_silent | 0 | 2 | 1236.167 | 93.083 (1) | 80.167 | 79.750 |
| readiness_silent | 0.1 | 0 | 1586.958 | 27.800 (1) | 27.033 | 26.867 |
| readiness_silent | 0.1 | 0.5 | 1475.467 | 42.275 (1) | 33.225 | 33.058 |
| readiness_silent | 0.1 | 2 | 1236.967 | 95.092 (1) | 82.150 | 81.725 |
| readiness_silent | 1 | 0 | 1594.083 | 72.500 (4) | 55.083 | 53.417 |
| readiness_silent | 1 | 0.5 | 1482.667 | 72.875 (1) | 61.125 | 59.458 |
| readiness_silent | 1 | 2 | 1244.167 | 113.167 (1) | 100.000 | 99.500 |

## Model timer versus the strong simple timer

| Notifications | Delay | Charge | Model wins | Ties | Model losses | Mean model − simple cost |
|---|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 0 | 12 | 0 | 0.000 |
| all | 0.5 | 0 | 0 | 12 | 0 | 0.000 |
| all | 2 | 0 | 1 | 10 | 1 | -0.417 |
| all | 0 | 0.1 | 0 | 12 | 0 | 0.000 |
| all | 0.5 | 0.1 | 3 | 9 | 0 | -0.042 |
| all | 2 | 0.1 | 1 | 10 | 1 | -0.425 |
| all | 0 | 1 | 0 | 12 | 0 | 0.000 |
| all | 0.5 | 1 | 3 | 9 | 0 | -0.417 |
| all | 2 | 1 | 1 | 10 | 1 | -0.500 |
| readiness_silent | 0 | 0 | 0 | 12 | 0 | 0.000 |
| readiness_silent | 0.5 | 0 | 0 | 12 | 0 | 0.000 |
| readiness_silent | 2 | 0 | 1 | 10 | 1 | -0.417 |
| readiness_silent | 0 | 0.1 | 9 | 3 | 0 | -0.167 |
| readiness_silent | 0.5 | 0.1 | 9 | 3 | 0 | -0.167 |
| readiness_silent | 2 | 0.1 | 1 | 10 | 1 | -0.425 |
| readiness_silent | 0 | 1 | 9 | 3 | 0 | -1.667 |
| readiness_silent | 0.5 | 1 | 9 | 3 | 0 | -1.667 |
| readiness_silent | 2 | 1 | 1 | 10 | 1 | -0.500 |

## Interpretation and limits

- Both timers use the same projected post-action state and known deliberation delay. The simple timer alarms at the next known event. The model timer skips deterministic events that leave the legal-action set unchanged. Both stop at unseen inspection results.
- The model timer is a supplied heuristic, not an optimal timing policy. A legal-action set can stay unchanged while action values change. Losing settings count against this implementation.
- Silent readiness can strand a report-only controller. Its large terminal loss is disclosed alongside completion counts in `summary.csv`, not interpreted as a general LLM disadvantage.
- Deliberation is a controlled constant service time on every decision, not measured API latency. A fast path for forced decisions is a future ablation.
- Repeated applications of eighteen settings do not create new independent case families. Twelve development cases support engineering diagnosis, not a conclusive superiority estimate.
- No matching exact optimizer was built for the charged, running-clock controller class. The program's 10%/5% headroom gates are therefore not certified by this probe.

## Qualification and artifacts

- Primary grid: 1440 native runs (576 tuning, 864 development).
- Legacy-equivalence episodes: 12; computed-selector diagnostics: 4.
- Physical/action trace records independently checked: 49405.
- Unique losslessly retained traces: 514.
- `manifest.json` binds source hashes, job descriptions and actual outcome streams before tuning. Those outcome streams are evaluator inputs only; controllers receive reports.
- `records.json.gz` retains every assignment and its trace identity. `trace_index.json` maps each identity to a compressed trace chunk; identical traces are stored once, never discarded.
- `tuning.json`, `summary.csv`, `parity.json`, `computed_diagnostics.json` and `audit.json` retain selection, accounting, parity and diagnostic results separately.

The next research step is to inspect the clock-policy failures and freeze an improved comparison on fresh cases before adding live LLM interpretation or model revision.
