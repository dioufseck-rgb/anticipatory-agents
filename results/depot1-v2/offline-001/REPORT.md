# Depot-1 v2 offline comparison

25 December 2026. Development evidence only; zero paid calls. The remaining twelve original probe runs remain held.

Exact means below concern the new finite quarterly workload law and stated policy classes, not the old continuous-time queue or a real-world optimum. Each fixed-plan search enumerates all 5,832 legal plans; only six constant plans satisfy the overtime cap. Sixty hours every quarter consumes 48 overtime hours and is illegal under the 24-hour allowance. The adaptive reference observes completed quarters only.

| Setting | Best constant | Best quarterly | Best adaptive | Quarterly saving | Additional adaptive saving |
|---|---:|---:|---:|---:|---:|
| V201 | $9,360.00 | $9,360.00 | $9,360.00 | $0.00 | $0.00 |
| V202 | $13,531.76 | $12,294.16 | $12,090.70 | $1,237.60 | $203.46 |
| V203 | $14,868.77 | $14,146.19 | $13,661.44 | $722.58 | $484.75 |
| V204 | $9,517.50 | $9,517.50 | $9,517.50 | $0.00 | $0.00 |

There is no universal percentage gate. One staffing step costs $780 per quarter. The additional adaptive saving is the maximum annual allowance for its incremental review, computation, model-building and maintenance costs. Dividing by three gives the break-even price of each after-quarter replanning; dividing by four also charges the initial review. Those costs are not included in operating outcomes. Stop after step 5 for review at this modest scale; no continuing experiment is drafted or launched.

## Fixed choices and adaptive branches

### V201

Best constant: ((36, 0.0), (36, 0.0), (36, 0.0), (36, 0.0)). Best fixed quarterly: ((36, 0.0), (36, 0.0), (36, 0.0), (36, 0.0)). Pairs are (booked hours, deferral fraction).

Adaptive deferral probabilities by quarter: [0, 0, 0, 0].

Break-even review costs: {'three_incremental_replans_dollars_each': 0.0, 'four_reviews_dollars_each': 0.0, 'excludes_build_and_fit_costs': True}.


### V202

Best constant: ((48, 0.0), (48, 0.0), (48, 0.0), (48, 0.0)). Best fixed quarterly: ((36, 0.0), (48, 0.0), (36, 0.0), (60, 0.0)). Pairs are (booked hours, deferral fraction).

Adaptive deferral probabilities by quarter: [0, 0, 0, 0].

Break-even review costs: {'three_incremental_replans_dollars_each': 67.819580078125, 'four_reviews_dollars_each': 50.86468505859375, 'excludes_build_and_fit_costs': True}.

- Quarter 2: observed opening (repair hours, overdue maintenance hours, overtime left) = [0, 0, 24]; choose [36, 0.0]; occupancy probability 0.93750.
- Quarter 2: observed opening (repair hours, overdue maintenance hours, overtime left) = [6, 0, 24]; choose [48, 0.0]; occupancy probability 0.06250.

### V203

Best constant: ((48, 0.0), (48, 0.0), (48, 0.0), (48, 0.0)). Best fixed quarterly: ((36, 0.0), (36, 0.0), (60, 0.0), (60, 0.0)). Pairs are (booked hours, deferral fraction).

Adaptive deferral probabilities by quarter: [0, 0, 0, 0.1953125].

Break-even review costs: {'three_incremental_replans_dollars_each': 161.581787109375, 'four_reviews_dollars_each': 121.18634033203125, 'excludes_build_and_fit_costs': True}.

- Quarter 2: observed opening (repair hours, overdue maintenance hours, overtime left) = [0, 0, 24]; choose [36, 0.0]; occupancy probability 0.62500.
- Quarter 2: observed opening (repair hours, overdue maintenance hours, overtime left) = [18, 0, 24]; choose [48, 0.0]; occupancy probability 0.12500.

### V204

Best constant: ((36, 0.0), (36, 0.0), (36, 0.0), (36, 0.0)). Best fixed quarterly: ((36, 0.0), (36, 0.0), (36, 0.0), (36, 0.0)). Pairs are (booked hours, deferral fraction).

Adaptive deferral probabilities by quarter: [0, 0, 0, 0].

Break-even review costs: {'three_incremental_replans_dollars_each': 0.0, 'four_reviews_dollars_each': 0.0, 'excludes_build_and_fit_costs': True}.


## Evidence-fitted and simple references

All fitted choices use only the packet, within a researcher-supplied structural family. Their values below are evaluated in the same hidden law as the full-law references. They are engineered diagnostic references, not LLM agents. The simple load rule and quarter-myopic chooser both adapt to observed opening stocks. The averages comparator is a fixed four-quarter plan. Comparing an adaptive rule with a fixed-plan optimum compares different information classes; the variable-case rule beating the fixed plan is not a solver failure.

| Setting | Packet fixed | Packet adaptive | Current | Simple load rule | Averages | Quarter-myopic |
|---|---:|---:|---:|---:|---:|---:|
| V201 | $9,360.00 | $9,360.00 | $13,500.00 | $9,360.00 | $9,360.00 | $9,360.00 |
| V202 | $12,294.16 | $12,090.70 | $16,356.07 | $12,733.74 | $12,639.91 | $12,588.82 |
| V203 | $14,146.19 | $13,661.44 | $19,248.30 | $14,127.91 | $14,856.32 | $14,947.54 |
| V204 | $9,517.50 | $9,517.50 | $14,976.00 | $10,140.00 | $9,517.50 | $9,517.50 |

## Limits and checks

- This redesign is a quarterly workload-stock process, not DEVS. It drops individual queue timing. All jobs in a quarter share a short/long work-severity draw. Corrective jobs share a quarter failure shock; these correlations are simplifying assumptions.
- Repair duration remains random (3 or 6 hours), and counts vary. Shared capacity, stock carryover, seasonal demand, paid absence and overtime conservation are explicit. Work may resume across quarter boundaries.
- Delay uses open repair-work hours with a half-quarter convention for new unserved work. It is not an estimate of individual waiting times.
- Corrective work depends on opening overdue maintenance, even when some of that work is cleared during the quarter.
- All best fixed plans use zero deferral. Adaptive probabilities are reported above; do not describe the entire two-dimensional action space as difficult if deferral remains trivial.
- Exact expectations have no Monte Carlo error. JSON includes predictive standard deviations and 5th/95th percentiles, which describe future variation, not parameter uncertainty. Historical-fit uncertainty is not propagated.
- The fitted reference knows the finite structural family. Feedback-unit identification may be ambiguous; all zero-error candidates are retained. One chosen fitted law does not prove the mechanism identified.
- Easy and deterministic cases tie across the three main references. The simple rule and averages also work in easy settings; all comparator rows are retained.
- Independent scalar ledger checks: 640; array/scalar path checks: 160. Backward DP agrees with forward occupancy expectation. Same observed prefix produces the same next action despite different future tapes.
- These results establish available operating value only. No LLM model-building, confirmation effectiveness, or constitution claim is established.

## What carries the adaptive gain

The objective is risk-neutral expected monetary cost, not service maximization. Adaptive policies save labor but accept more delay and terminal repair work than the best fixed quarterly plans. Predictive cost standard deviation increases in both stochastic settings. In V202, labor falls $746.48 while delay rises $173.11 and terminal charges rise $371.60. In V203, labor falls $975.00 while terminal charges rise $493.59. This tradeoff follows the stated norm; it is not uniformly better service.

A post-result action-set diagnostic restricts adaptive choices to zero deferral while retaining every other setting. The loss is $0 in V201, V202 and V204, and $1.27 per year in V203. Almost all adaptive value therefore comes from adjusting technician hours; maintenance deferral remains economically nearly trivial here. The diagnostic is stored separately and is not a new tuned setting.

Packet-fitted choices matching full-law choices demonstrate robustness on these records and settings. They do not identify the hidden mechanism, establish model-building skill, or measure uncertainty across independently generated evidence packets.
