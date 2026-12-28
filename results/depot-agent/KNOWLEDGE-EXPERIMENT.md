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
