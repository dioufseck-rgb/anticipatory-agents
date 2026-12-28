# Depot agents on the rebuilt Depot-2: results to 28 December 2026

All runs: Claude Opus 5.6 at high effort, higher labor price ($120 regular, $180 overtime),
productivity drops in week 48. Costs are two-year depot costs. Three pasts, each with its
own future. Ten live runs.

## Arms

| Arm | How it works |
|---|---|
| Situated, modeling section | Takes over once, writes code that runs the depot weekly, sets its own alarms, is called back on an alarm. Its constitution has a modeling section. |
| Situated, control | The same without the modeling section. Nothing it is told mentions models or simulation. |
| Direct | The LLM is called every Monday with all records and its own notes, and decides. No code tool. |

## Live runs: two-year depot cost

| | Past 1 | Past 2 | Past 3 |
|---|---:|---:|---:|
| Informed planner (told the true law) | $904,454 | $880,056 | $825,169 |
| Situated, modeling section | $959,533 | $877,185 | $831,137 |
| Situated, control | $984,153 | $867,754 | $839,424 |
| Always 48 hours, 4 starts | $986,065 | $877,577 | $905,400 |
| Direct | $1,608,135 | $1,533,147 | $1,112,159 |
| Usual plan (40 hours, 4 starts) | $2,545,082 | $1,775,395 | $2,235,114 |

Against always 48/4:

| | Past 1 | Past 2 | Past 3 |
|---|---:|---:|---:|
| Situated, modeling section | 2.7% cheaper | level | 8.2% cheaper |
| Situated, control | 0.2% cheaper | 1.1% cheaper | 7.3% cheaper |
| Direct | 63.1% dearer | 74.7% dearer | 22.8% dearer |

Cost before week 48 and from week 48:

| | Past 1 | Past 2 | Past 3 |
|---|---:|---:|---:|
| Situated, modeling section | $384,331 / $575,202 | $362,119 / $515,067 | $320,721 / $510,416 |
| Situated, control | $347,203 / $636,950 | $337,736 / $530,018 | $324,138 / $515,286 |
| Direct | $423,936 / $1,184,199 | $341,859 / $1,191,288 | $313,914 / $798,246 |

On pasts 2 and 3 the direct agent is level with the situated agents until week 48. The gap
opens after the change. From week 48 the direct agent bought about the same labor and
started as many preventive jobs as the modeling-section agent. It had 25, 33 and 16
breakdowns against 4, 0 and 1, and paid 2.7 to 4.9 times as much in late-job penalties.

## Live runs: LLM cost, calls and answered call-backs

| | Past 1 | Past 2 | Past 3 |
|---|---:|---:|---:|
| Situated, modeling section | $1.85, 31 calls, 2 | $4.02, 77 calls, 8 | $2.27, 40 calls, 3 |
| Situated, control | $1.57, 27 calls, 2 | $3.60, 63 calls, 7 | $1.93, 34 calls, 3 |
| Direct | $10.26, 104 calls | $8.91, 104 calls | $9.06, 104 calls |

Situated agents cost $1.57 to $4.02 (mean $2.54). The direct agent cost $8.91 to $10.26
(mean $9.41). Budgets: $12 for every arm on pasts 2 and 3. On past 1 the situated agents had
$8 and the direct agent $12.

## A seventh situated run under a $5 budget

The first run on past 2 (modeling section, 52202622502) had a $5 budget. It reached the budget
in week 59, in the middle of a repair. Its alarm rang in each of the remaining 44 weeks and
was not answered.

- Through week 59 it cost $438,739, against $448,156 for always 48/4.
- From week 60 it cost $1,298,412, against $429,420. Two-year cost: $1,737,151.
- The depot ran on the week-56 code, which the agent had retuned after four weeks of few
  repair arrivals.
- Its final code is also weak on other futures (see the re-tests).

It is reported as a separate run. The past-2 column above holds a new agent with a $12 budget.

## Free re-tests: each agent's code alone on futures 101-108

Forty two-year episodes per version: five kinds of hidden change at week 48, eight futures
each. No LLM calls, call-backs not answered, no fallback weeks in any final version.

| Agent | Takeover code against always 48/4 | Final code against always 48/4 | Final code against informed planner | Final code cheaper than 48/4 |
|---|---:|---:|---:|---:|
| Past 1, modeling section | 148.3% dearer | 5.7% cheaper | 2.4% dearer | 36 of 40 |
| Past 1, control | 5.7% cheaper | 6.3% cheaper | 1.9% dearer | 39 of 40 |
| Past 2, modeling section, $12 | 265.9% dearer | 6.2% cheaper | 1.9% dearer | 37 of 40 |
| Past 2, control | 2.0% cheaper | 6.8% cheaper | 1.2% dearer | 40 of 40 |
| Past 3, modeling section | 5.7% cheaper | 6.8% cheaper | 1.3% dearer | 39 of 40 |
| Past 3, control | 7.0% cheaper | 6.8% cheaper | 1.3% dearer | 40 of 40 |
| Past 2, modeling section, $5 | 101.7% dearer | 22.1% dearer | 32.6% dearer | 28 of 40 |

Final code, mean cost in $ thousand by kind of change:

| Hidden change at week 48 | P1 modeling | P1 control | P2 modeling $12 | P2 control | P3 modeling | P3 control | P2 modeling $5 | Always 48/4 | Informed | Usual |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 655 | 656 | 659 | 663 | 655 | 660 | 658 | 735 | 653 | 689 |
| More work | 771 | 764 | 759 | 763 | 768 | 762 | 777 | 809 | 750 | 1,034 |
| Lower productivity | 851 | 866 | 832 | 840 | 839 | 838 | 1,577 | 888 | 841 | 1,992 |
| Failure law | 669 | 666 | 666 | 670 | 666 | 668 | 672 | 735 | 659 | 689 |
| New job type | 832 | 804 | 845 | 802 | 809 | 805 | 1,211 | 841 | 786 | 1,402 |

## Findings

- **Situated against direct.** On each of three pasts the direct agent cost more than both
  situated agents: 65%, 76% and 33% more than their mean. It also cost 3.7 times as much in
  LLM calls.
- **Situated against the references.** The six situated agents with a $8 or $12 budget ended
  between level with and 8.2% below always 48/4, and between 1.4% below and 8.8% above the
  informed planner. Their final code, re-tested on 40 other futures, is 5.7% to 6.8% cheaper
  than always 48/4 and 1.2% to 2.4% dearer than the informed planner.
- **All seven situated agents built a simulator of the depot** and planned with it, with or
  without the modeling section.
- **The modeling section made no consistent difference in live cost.** It was 2.5% cheaper on
  past 1, 1.1% dearer on past 2 and 1.0% cheaper on past 3.
- **Takeover code differs by arm in this sample.** Three of four modeling-section agents wrote
  takeover code that failed badly under an unseen change; two of the three repaired it after
  call-backs. All three control agents wrote takeover code that held up. Seven agents are too few to
  conclude.
- **Budget matters.** One situated agent of seven failed. It had the smallest budget, was
  locked out for 44 weeks, and its code was weak on other futures.

## Limits

- Three pasts. One kind of change in the live runs. The other four kinds appear only in
  re-tests of frozen code.
- Two situated agents and one direct agent per past, plus the $5 run.
- Budgets were not the same in every run: $8 for the situated agents on past 1, $12 on pasts
  2 and 3, $5 for the seventh run. Only the $5 budget was reached.
- The harness answers at most eight call-backs in a run. One agent used all eight.
- Later versions were written after seeing their own future, with a productivity drop.
- Unanswered call-backs make an early version look worse under stress than it would be in
  operation.
- Saved alarm lists silence some alarms early in a re-test.
- Agents limit their weekly computation by the clock, and some print timings. A saved run
  therefore cannot be replayed call for call. Live runs and re-tests used the same kind of
  GitHub runner.
- On past 2, always 48/4 is as good as the informed planner (0.3% apart), so that past shows
  little room above the fixed rule.

Runs and re-tests are listed in `README.md`. Summarize a re-test with
`python -m studies.depot_agent.evaluate --summarize <folder>`.
