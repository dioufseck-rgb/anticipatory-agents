# Depot agents on the rebuilt Depot-2: results to 27 December 2026

All runs: Claude Opus 5.6 at high effort, higher labor price ($120 regular, $180 overtime),
past 1. Costs are two-year depot costs. One agent per arm, so treat arm differences as
provisional.

## Arms

| Arm | How it works |
|---|---|
| Situated, modeling section | Takes over once, writes code that runs the depot weekly, sets its own alarms, is called back on an alarm. Its constitution has a modeling section. |
| Situated, control | The same without the modeling section. Nothing it is told mentions models or simulation. |
| Direct | The LLM is called every Monday with all records and its own notes, and decides. No code tool. |

## Live runs: same past and future, productivity drops in week 48

| | Before week 48 | From week 48 | Two years | LLM cost | LLM calls |
|---|---:|---:|---:|---:|---:|
| Informed planner (told the true law) | $350,492 | $553,962 | $904,454 | | |
| Situated, modeling section (52130824716) | $384,331 | $575,202 | $959,533 | $1.85 | 31 |
| Situated, control (52153672610) | $347,203 | $636,950 | $984,153 | $1.57 | 27 |
| Always 48 hours, 4 starts | $364,765 | $621,300 | $986,065 | | |
| Direct (52156785824) | $423,936 | $1,184,199 | $1,608,135 | $10.26 | 104 |
| Usual plan (40 hours, 4 starts) | $386,163 | $2,158,919 | $2,545,082 | | |

On one future, gaps of a few percent are noise: the informed planner's own cost moved between
$896,667 and $937,002 when only its forecast seeds changed.

Both situated agents built an event simulator that replays the past year's weekly costs,
chose each week by simulating all nine actions, and were called back twice by their own
alarms (weeks 18 and 52; weeks 17 and 52). Both added a running estimate of work speed in
week 52 and advised the manager to find out what changed on site.

The direct agent noticed the slowdown by week 52. In weeks 54 to 59 it skipped preventive
starts in four weeks to clear late repairs. Overdue preventive jobs then caused breakdowns,
and weekly cost peaked at $40,800 in week 79. It reasoned with weekly arithmetic and did
not simulate.

## Free re-tests: each saved version alone on futures 101-108

240 two-year episodes, no LLM calls, call-backs not answered, no fallback weeks. Mean cost,
$ thousand. Versions: 0 = takeover, 1 = after the first call-back, 2 = after the second.

| Hidden change at week 48 | Modeling 0 | Modeling 1 | Modeling 2 | Control 0 | Control 1 | Control 2 | Always 48/4 | Informed | Usual |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 659 | 652 | 655 | 659 | 657 | 656 | 735 | 653 | 689 |
| More work | 1,290 | 767 | 771 | 766 | 768 | 764 | 809 | 750 | 1,034 |
| Lower productivity | 5,052 | 1,007 | 851 | 878 | 966 | 866 | 888 | 841 | 1,992 |
| Failure law | 715 | 666 | 669 | 669 | 666 | 666 | 735 | 659 | 689 |
| New job type | 2,236 | 827 | 832 | 806 | 808 | 804 | 841 | 786 | 1,402 |

Over all 40 futures, against always 48/4 (standard error across the 8 futures):

| | Version 0 | Version 1 | Version 2 |
|---|---:|---:|---:|
| Modeling section | 148.3% dearer, cheaper in 22 | 2.2% cheaper (2.0), in 31 | 5.7% cheaper (0.7), in 36 |
| Control | 5.7% cheaper (0.6), in 37 | 3.6% cheaper (1.7), in 35 | 6.3% cheaper (0.6), in 39 |

Final versions against the informed planner: modeling section 2.4% dearer, control 1.9% dearer.
Final control minus final modeling section: 0.5% of the always-48/4 mean in the control's
favor (standard error 0.4); the control was cheaper in 21 of 40.

## What this supports so far

- An agent that builds and operates through its own model ran this depot at about 6% below
  the best fixed plan and within about 2% of a planner that is told the true law.
- The direct agent cost 63% more than always 48/4 on the one future tried, with about six
  times the LLM cost. The same failure appeared on the earlier stand-in depot.
- The modeling section made no measurable difference. Without it the agent still built,
  monitored and repaired a model.
- Takeovers differ. One agent's first code was fragile under stress and was put right by its
  own alarm and first call-back; the other's first code was sound.

## Limits

- One agent per arm and one past. One direct run on one future.
- Later versions were written after seeing future 1, with a productivity drop.
- Unanswered call-backs make an early version look worse under stress than it would be in
  operation.
- Saved alarm lists silence some alarms early in a re-test, so alarm timing is measured only
  for version 0.
- Agents limit their weekly computation by the clock. Live runs and re-tests used the same
  kind of GitHub runner.

Re-tests: `52130824716/retest-52135324601` and `52153672610/retest-52157150617`. Summarize either with
`python -m studies.depot_agent.evaluate --summarize <folder>`.
