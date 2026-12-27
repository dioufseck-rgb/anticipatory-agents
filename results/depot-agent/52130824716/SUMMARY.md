# Run 52130824716: situated agent, two years, lower productivity from week 48

Rebuilt Depot-2, higher labor price ($120 regular, $180 overtime). Claude Opus 5.6, high
effort, modeling constitution. Past 1, future 1. LLM cost $1.85 in 31 calls. No fallback weeks.

## Live run

| Same past and future | Two-year cost |
|---|---:|
| Informed planner (told the true law every week) | $904,454 |
| **Agent** | **$959,533** |
| Always 48 hours, 4 preventive starts | $986,065 |
| Usual plan (40 hours, 4 starts) | $2,545,082 |

The informed planner's cost on this one future ranged from $896,667 to $937,002 across four
forecast seed pools. Single-future gaps of a few percent are within that noise.

The agent's saved code has three versions:

| Version | Committed | What changed |
|---|---|---|
| 0 | Takeover | Event simulator that replays past weekly costs; weekly choice by simulating all nine actions |
| 1 | Week 18, own alarm on incidents | Breakdown risk re-estimated from new incidents; preventive work may wait one week at most |
| 2 | Week 52, own alarm on work speed | Running estimate of work speed; rules depend on it |

Productivity changed in week 48. The alarm came in week 52.

## Free re-test of each version (retest-52135324601)

Each version ran alone on futures 101-108 in every condition: 120 two-year episodes, no LLM
calls, call-backs not answered. All completed with no fallback weeks. Mean cost, $ thousand:

| Hidden change at week 48 | Version 0 | Version 1 | Version 2 | Always 48/4 | Informed planner | Usual plan |
|---|---:|---:|---:|---:|---:|---:|
| None | 659 | 652 | 655 | 735 | 653 | 689 |
| More work | 1,290 | 768 | 771 | 809 | 750 | 1,034 |
| Lower productivity | 5,052 | 1,007 | 851 | 888 | 841 | 1,992 |
| Failure law | 715 | 666 | 669 | 735 | 659 | 689 |
| New job type | 2,236 | 827 | 832 | 841 | 786 | 1,402 |

Version 2 against always 48/4: 5.7% cheaper over all 40 futures (standard error 0.7 points
across the 8 futures), cheaper in 36 of 40. Against the informed planner: 2.4% dearer, cheaper
in 7 of 40.

Alarms of version 0 after a change, by future: lower productivity in weeks 51-53 (all 8), new
job type in weeks 49-51 (all 8), more work in weeks 53-67 (all 8), failure law in weeks 49-70
(all 8). With no change, version 1 raised an alarm before week 48 in 1 of 8 futures.

## Limits

- One agent and one past. Another takeover could write different code.
- Versions 1 and 2 were written after seeing future 1. Version 2 was written after a
  productivity drop, so its result in that condition is partly tuned to that kind of change.
- Unanswered call-backs make version 0 look worse under stress than it would be in operation,
  where its alarm brings the LLM back.
- Version 2's saved alarm list silences some alarms early in a re-test, so its alarm timing is
  not measured here.
- The agent's weekly code limits itself by the clock (7 seconds). The live run and the re-test
  used the same kind of GitHub runner.

Reproduce: `python -m studies.depot_agent.evaluate --summarize results/depot-agent/52130824716/retest-52135324601`
