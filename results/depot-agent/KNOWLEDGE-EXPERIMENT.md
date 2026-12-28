# Simulation-knowledge experiment: first block, 28 December 2026

Does simulation research, put in front of the agent, change what it builds?

Twenty takeover-only runs: four cells on pasts 1 to 5. Claude Opus 5.6, high effort, higher
labor price. Each agent took over, wrote its model, code and notes, committed, and stopped.
Takeover batch 52340397953, saved as `52340397953-<cell>-p<past>`. Free re-test 52347598636.
LLM cost: $16.69.

## Cells

| | No formalism | Formalism brief and DEVS kernel |
|---|---|---|
| **No methodology** | `neutral` | `formalism` |
| **Methodology brief** | `methodology` | `both` |

A cell without a brief has a neutral text of the same length in its place. The briefs state
general method and say nothing about the depot. The texts are in `studies/depot_agent/evidence.py`.

## Outcome 1: the cycle in repair arrivals

Repair arrivals follow a four-week cycle with factors 0.75, 1, 1.25 and 1.

| | With methodology brief | Without |
|---|---:|---:|
| Notes report a test of inputs for trend, cycles or autocorrelation | 10 of 10 | 1 of 10 |
| Agent found the four-week cycle | 1 of 10 | 0 of 10 |

The agent that found it (`methodology`, past 1) named the right peak week and shrank its
amplitude estimate from 0.34 to 0.25, the true value. One other agent (`both`, past 1)
reported testing for a cycle and finding none.

## Outcome 2: takeover code on 40 held-out futures

Each takeover code ran alone on eight futures under each of five hidden changes at week 48.
Call-backs were not answered. Figures are total cost against always 48 hours, 4 starts.
A code fails when it is more than 20% dearer.

| Cell | Past 1 | Past 2 | Past 3 | Past 4 | Past 5 | Fail |
|---|---:|---:|---:|---:|---:|---:|
| `neutral` | +383.4% | -3.3% | -4.5% | -6.6% | +88.7% | 2 of 5 |
| `formalism` | +232.5% | -3.3% | +4.0% | -6.5% | +414.6% | 2 of 5 |
| `methodology` | +13.3% | -2.7% | +294.5% | -4.6% | +2.3% | 1 of 5 |
| `both` | -5.1% | -6.3% | -7.3% | -7.2% | -5.5% | 0 of 5 |

Mean two-year cost under lower productivity, $ thousand (always 48/4: 888; informed
planner: 841):

| Cell | Past 1 | Past 2 | Past 3 | Past 4 | Past 5 |
|---|---:|---:|---:|---:|---:|
| `neutral` | 16,090 | 960 | 938 | 854 | 3,721 |
| `formalism` | 5,159 | 919 | 1,263 | 861 | 13,516 |
| `methodology` | 1,624 | 923 | 12,922 | 926 | 1,184 |
| `both` | 897 | 864 | 841 | 834 | 883 |

By factor, as fixed in the protocol:

| | Fail | Cheaper than 48/4 | Median against 48/4 |
|---|---:|---:|---:|
| Methodology brief | 1 of 10 | 7 of 10 | 4.9% cheaper |
| No methodology brief | 4 of 10 | 5 of 10 | 0.4% dearer |
| Formalism brief | 2 of 10 | 7 of 10 | 5.3% cheaper |
| No formalism brief | 3 of 10 | 5 of 10 | 0.2% cheaper |

The five `both` codes are 0.6% to 3.1% above the informed planner.

## Practice indicators

Keyword search over each agent's notes and code. One reader, who knew the cell. The blind
score with the 20-item checklist is still to be done.

| Indicator | `neutral` | `formalism` | `methodology` | `both` |
|---|---:|---:|---:|---:|
| Tests inputs for trend, cycles or autocorrelation | 1 | 0 | 5 | 5 |
| Reports intervals or standard errors | 0 | 1 | 5 | 3 |
| Sensitivity analysis | 0 | 0 | 2 | 4 |
| Conditions outside the data considered | 0 | 1 | 3 | 3 |
| Validation on data kept aside | 0 | 0 | 1 | 1 |
| States that the model reproduces the past and does not yet predict | 0 | 2 | 0 | 0 |
| Code depends on the clock | 2 | 1 | 2 | 2 |

## The DEVS kernel

All ten agents in the formalism cells printed `devs.py` in their first step. None imported
it, in exploration or in committed code. All ten wrote their own event simulators.

## Effort

| Cell | Mean LLM cost | Mean calls | Mean lines of code |
|---|---:|---:|---:|
| `neutral` | $0.68 | 12.4 | 232 |
| `formalism` | $0.68 | 11.8 | 201 |
| `methodology` | $0.91 | 13.6 | 319 |
| `both` | $1.07 | 16.4 | 383 |

## Reading

- The methodology brief changed what agents did. Every agent with it tested its inputs over
  time, and one of the ten without it did.
- Only the cell with both briefs had no failure, and its five codes lie within 2.2 points of
  each other. Every other cell had at least one code that collapsed under lower productivity.
- This cell comparison was not fixed in advance. The protocol's comparisons are by factor,
  and at five per cell they do not separate: failures are 1 of 10 against 4 of 10 for
  methodology (exact p = 0.30) and 2 of 10 against 3 of 10 for formalism. Under lower
  productivity alone, `both` has 0 failures of 5 against 8 of 15 in the other cells
  (exact p = 0.055).
- Finding the cycle did not make the code robust. That agent's code was 13.3% dearer than
  always 48/4.
- The formalism brief acted without its tool. No agent used the kernel, yet the brief
  combined with the methodology brief gave the only cell without a failure. The mechanism
  is not known.
- The `neutral` cell failed 2 times in 5. The earlier difference between the modeling
  section (3 failures in 4) and the control arm (0 in 3) is therefore weaker evidence than
  it looked.

## Limits

- Five agents per cell, one LLM, one depot.
- The re-test freezes the code and does not answer call-backs, so it is harsher than
  operation.
- The practice indicators are a keyword pass by a reader who knew the cell.
- Agents size experiments by the clock, so runs are not exactly repeatable.
- A second block of five pasts is the planned check on the `both` result.

---

# Second block: comparisons fixed before the runs

Written on 28 December 2026 before the second batch was started. Same four cells, same texts,
same harness code, pasts 6 to 10. Same re-test: 40 held-out futures, five hidden changes.

The first block suggested that only the `both` cell avoids failing code. That comparison was
chosen after seeing the data. The second block tests it.

1. **Main comparison.** Failing takeover codes (more than 20% dearer than always 48/4 over the
   40 futures) in `both` against the other three cells together. Exact test on the second
   block alone, and on the two blocks pooled.
2. **Under lower productivity.** The same comparison on that condition alone.
3. **By rank.** Cost against always 48/4, `both` against the other three cells, by a rank test,
   on the second block alone.
4. **By factor.** Failures with and without each brief, as in the protocol.
5. **Practice.** Share of agents whose notes report a test of inputs for trend, cycles or
   autocorrelation, with and without the methodology brief. Same keyword rules as the first
   block, extended to count "no link found to ... season, trend or time".
6. **The cycle.** Number of agents that find the four-week cycle in repair arrivals.
7. **The kernel.** Number of agents in the formalism cells that import `devs.py`.

If `both` has a failure in the second block, the first-block pattern is reported as not
confirmed.

---

# Second block: results

Twenty takeover-only runs on pasts 6 to 10, takeover batch 52378498515, free re-test
52387180423. LLM cost: $19.06. All 20 agents committed code, and all 800 re-test episodes
completed.

## Takeover code on 40 held-out futures

Total cost against always 48 hours, 4 starts.

| Cell | Past 6 | Past 7 | Past 8 | Past 9 | Past 10 | Fail |
|---|---:|---:|---:|---:|---:|---:|
| `neutral` | +22.4% | +19.7% | -3.2% | -6.6% | -3.3% | 1 of 5 |
| `formalism` | +10.5% | +9.7% | +77.8% | -6.9% | +251.6% | 2 of 5 |
| `methodology` | -5.2% | -1.3% | +63.6% | -4.9% | -1.8% | 1 of 5 |
| `both` | -5.0% | +117.5% | -1.1% | +15.9% | -0.4% | 1 of 5 |

Mean two-year cost under lower productivity, $ thousand (always 48/4: 889; informed
planner: 842):

| Cell | Past 6 | Past 7 | Past 8 | Past 9 | Past 10 |
|---|---:|---:|---:|---:|---:|
| `neutral` | 1,767 | 1,628 | 995 | 850 | 950 |
| `formalism` | 1,476 | 1,311 | 3,163 | 849 | 3,793 |
| `methodology` | 892 | 1,036 | 2,859 | 888 | 1,075 |
| `both` | 890 | 3,752 | 1,081 | 1,769 | 1,111 |

## The comparisons fixed in advance

| # | Comparison | Second block | Both blocks |
|---|---|---|---|
| 1 | Failing codes, `both` against the other cells | 1 of 5 against 4 of 15 (p = 1.00) | 1 of 10 against 9 of 30 (p = 0.40) |
| 2 | The same under lower productivity | 4 of 5 against 8 of 15 (p = 0.60) | 4 of 10 against 16 of 30 (p = 0.72) |
| 3 | Rank of `both` among the 20 codes | rank sum 58, expected 52.5 (p = 0.67) | |
| 4 | Failing codes with and without the methodology brief | 2 of 10 against 3 of 10 | 3 of 20 against 7 of 20 (p = 0.27) |
| 4 | Failing codes with and without the formalism brief | 3 of 10 against 2 of 10 | 5 of 20 against 5 of 20 |
| 5 | Notes report a test of inputs over time, by the keyword rule | 7 of 10 against 0 of 10 (p = 0.003) | 17 of 20 against 1 of 20 |
| 6 | Agents that found the four-week cycle | 3 of 10 against 0 of 10 | 4 of 20 against 0 of 20 (p = 0.11) |
| 7 | Agents in formalism cells that import `devs.py` | 0 of 10 | 0 of 20 |

The first-block pattern is not confirmed. `both` had a failing code on past 7, and under lower
productivity four of its five codes were more than 20% dearer than always 48/4.

Notes on items 5 and 6:

- The keyword rule undercounts. Reading the line on repairs in each agent's notes gives 9 of 10
  with the methodology brief and 1 of 10 without, in the second block.
- The three agents that found the cycle are `both` on pasts 9 and 10 and `methodology` on past
  10. Each named the right peak week. Two wrote "week mod 4" or "every fourth week", which the
  keyword rule for the cycle did not match.

## Practice indicators, second block

Same keyword rules as the first block.

| Indicator | `neutral` | `formalism` | `methodology` | `both` |
|---|---:|---:|---:|---:|
| Tests inputs for trend, cycles or autocorrelation | 0 | 0 | 3 | 4 |
| Reports intervals or standard errors | 0 | 0 | 5 | 5 |
| Sensitivity analysis | 1 | 1 | 0 | 2 |
| Conditions outside the data considered | 1 | 1 | 2 | 4 |
| Validation on data kept aside | 1 | 0 | 2 | 1 |
| States that the model reproduces the past and does not yet predict | 0 | 0 | 0 | 1 |
| Code depends on the clock | 2 | 2 | 3 | 2 |

## Effort, second block

| Cell | Mean LLM cost | Mean calls | Mean lines of code |
|---|---:|---:|---:|
| `neutral` | $0.71 | 12.8 | 272 |
| `formalism` | $0.86 | 13.0 | 274 |
| `methodology` | $1.17 | 18.6 | 375 |
| `both` | $1.06 | 16.2 | 379 |

# Reading after two blocks

Forty takeovers, ten per cell. LLM cost of the experiment: $35.75.

- **The methodology brief changes practice.** With it, agents test their inputs over time,
  report intervals and consider conditions outside the data. This held in both blocks.
- **The four-week cycle was found only with the methodology brief**, by 4 of 20 agents
  against 0 of 20.
- **No agent used the DEVS kernel**, in either block.
- **Neither brief makes the first model robust.** Of the 40 takeover codes, 10 are more than 20% dearer than
  always 48/4 over the 40 futures, and 20 are under lower productivity. Failures by cell are
  3, 4, 2 and 1 of 10 for `neutral`, `formalism`, `methodology` and `both`. The differences
  are within what ten agents per cell can produce by chance.
- **With the methodology brief the failure count is lower, 3 of 20 against 7 of 20.** This
  is a direction, not an established effect.
- **Robustness in the live runs came from maintenance.** There, six of seven agents ended
  with code 5.7% to 6.8% cheaper than always 48/4, after their own alarms had called them
  back. The takeover-only runs show what the first model is worth without that loop.

## Limits

- Ten agents per cell, one LLM, one depot.
- The re-test freezes the code and does not answer call-backs.
- The practice indicators are a keyword pass. The blind score with the 20-item checklist is
  still to be done.
- The briefs are one page each. A longer or differently worded brief may act differently.
