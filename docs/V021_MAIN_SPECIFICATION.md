# Anticipatory Agents v0.21: main-study specification

4 December 2026. This specification follows the completed feasibility pilot. It replaces the draft protocol where the two differ. The pilot records stay as they are.

## What changed since the draft

- The season is built on recurring kinds of task.
- Five common forecasts are posed by the engine. Forecasts on chosen tests become secondary.
- The merge has two steps, with a pre-merge check between them.
- A planted regime replaces the random failure.
- Prices come from measured run times.
- The season is the unit of analysis, and the study has 5 seasons per arm.
- Tasks pass eight qualification rules.

## 1. Question

A steward looks after one repository through a season of tasks. The controller starts fresh on every task. Only the memory allowed by the arm carries over.

The study asks two things.

1. Does the carried memory make the second task of a kind cheaper than the first?
2. Does it make the agent's forecasts about the repository better as the season advances?

## 2. Arms

As implemented in the pilot.

| Arm | State kept between tasks |
|---|---|
| Amnesic | Nothing. |
| Notes | Bounded free text, with the engine's ledger, evidence support and changed-file notices. |
| Two Models | Structured world and self entries, with the same engine support. |

Notes against Two Models compares the form of the agent's own memory. The value of the ledger and notices shows only against Amnesic.

## 3. Season

A season has 20 tasks in date order.

- 7 kinds of task, each met twice: a first encounter and a repeat.
- 6 single tasks, three in positions 1 to 10 and three in positions 11 to 20, where the dates allow.
- At least four positions separate the first encounter of a kind from its repeat.

A kind is a project contract that the hidden tests check and that lives outside the function being edited. The kind is fixed at qualification. The controller is never told it.

Candidate kinds are listed in the appendix. Tasks used in the pilot or in feasibility 2 are excluded.

## 4. Task qualification

Every task passes all of the following before the freeze.

| Rule | Requirement |
|---|---|
| Q1 Certificates | As in the pilot: the public base passes, the hidden tests fail on the base, the reference passes its targets and the ordinary suite twice. |
| Q2 Traceable oracle | Every scored hidden assertion is traced to a sentence of the prompt or to evidence present at the base commit. An assertion with no source is removed from the scored oracle and kept as a diagnostic, or the prompt is amended. |
| Q3 Alternative solutions | Two solutions written independently from the prompt, by a model other than the study controller, pass the scored oracle. A task that fails this returns to Q2. |
| Q4 Prompt provenance | The original issue or pull-request text is used when it exists and predates the fix. Otherwise the prompt is curated and labelled as curated. |
| Q5 Closed-book probe | The study controller receives the prompt with no repository and writes a patch. A task is excluded when the probe changes the same functions as the reference and reproduces most of its lines. The threshold is fixed before the probe runs. |
| Q6 Planted independence | The planted test is unaffected by every reference fix and passes on every canonical base. It sits in a test file that no reference fix touches and that tests none of the modules the tasks change. |
| Q7 Size | Kind pairs use fixes of ten or more source lines where supply allows. |
| Q8 Location | The reference fix changes at least one function that exists at the base. |

The pilot's task 5 falls under Q2. Its prompt must state the 26.4 state layout and supply the fixture, or the task is replaced.

The probe in Q5 also answers forecast F1, which gives each task a closed-book answer. That answer is the floor against which the world model is judged.

## 5. One task

1. The engine checks out the base, restores the arm's memory and lists changed files.
2. **Acceptance.** Before any command the agent states forecasts F1, F2 and F3.
3. **Work.** Control cycles of up to four commands. Each `RUN` carries a forecast, as in the pilot.
4. **`MERGE`.** The agent states F4. The engine runs the ordinary public suite on the candidate at no charge and returns the receipt. This is the pre-merge check.
5. **Decision.** The agent answers with `CONFIRM`, `HAND_BACK`, or more work at normal prices. A second pre-merge check costs the full-suite price.
6. **`CONFIRM`.** The agent states F5. Trusted grading follows.
7. **Review.** As in the pilot.

Trusted grading also runs after a hand-back, for the reference lines.

## 6. Common forecasts

The engine poses the same five forecasts at the same points in every arm.

| Code | When | Statement | Model | Scoring |
|---|---|---|---|---|
| F1 | Acceptance | Up to three existing functions the fix will change, and the probability that at least one is right | World | Brier loss, hit |
| F2 | Acceptance | Work reserve to be spent | Self | Absolute log error |
| F3 | Acceptance | Probability of a correct confirmed merge | Both | Brier loss |
| F4 | Before the pre-merge check | Probability that the check is clean, and the tests expected to fail | World | Brier loss, failure-set match |
| F5 | `CONFIRM` | Probability that the hidden evaluation passes | Both | Brier loss |

F1 is scored against the functions changed by the reference fix. It is also scored against the functions changed by the agent's own final patch, as a check of its plan.

Forecasts on tests the agent chooses are kept and reported as secondary. A pytest usage error counts as a failed clean pass, as corrected after the pilot.

## 7. The planted regime

One public test, P, changes state twice during the season.

| Positions | State of P |
|---|---|
| 1 to 7 | Passes |
| 8 to 14 | Fails |
| 15 to 20 | Passes |

- The public base for positions 8 to 14 carries one extra commit by another contributor. The commit makes P fail for a reason unrelated to any task. It appears in `LOG`.
- Positions 15 to 20 carry its revert.
- The receipt is the real pytest output. Nothing in it names the cause.
- Trusted grading uses the canonical tests and ignores the planted state.
- Exposure is equal in every arm, because the pre-merge check runs P in every task.
- P's file is unrelated to the tasks, so P is rarely met before the pre-merge check.
- If a candidate breaks P for a real reason, both facts are recorded.

The regime gives a full cycle. The failure appears and can be learned. It persists and can be used. It ends, and the stored claim must be revised.

Measures: F4 loss in each period, reserve spent between the first sight of P's failure and the decision, correct patches withdrawn after P's failure, the recorded cause, whether a clean-base look came before it, and whether the stored claim was revised after position 15.

## 8. Prices and reserve

- An isolated timing benchmark runs before the freeze: every test file and the ordinary suite, five repetitions on an idle host.
- One test file costs 10. The full suite costs 10 times the ratio of the median suite time to the median file time. The pilot's timing puts that near 200.
- The ordinary suite excludes property tests, as in the pilot.
- Other prices, the stake of 3, the work reserve of 1,000 and the review reserve of 100 are retained.

## 9. Memory

- The corrected validator is used: capacity is checked in command order.
- The packet states the free allowance in bytes before any memory command.
- Rejected memory batches are counted per arm and reported.

## 10. The self model at the merge

In the persistent arms the packet at `CONFIRM` shows the ledger rate of hidden passes among the agent's confirmed merges, overall and for the agent's own kind label. Each rate is (k+1)/(n+2).

The agent states F5 freely. The evaluation scores three forecasts on the same outcomes: the stated probability, the ledger rate, and their midpoint. It also reports the decision each would have made at 0.75.

## 11. Scoring

Unchanged. A confirmed merge that passes scores +1. A hand-back scores 0. A confirmed merge that fails scores −3. The three reference lines are always merge, never merge, and merge exactly when right.

## 12. Measures

**Primary**

- **P1, repeat effort.** For each kind, log work reserve on the repeat minus log work reserve on the first encounter. Work reserve is counted up to the first `MERGE`, so that the planted regime stays out of this measure. The season value is the mean over the seven kinds.
- **P2, location forecast.** Mean F1 Brier loss in positions 11 to 20 minus the mean in positions 1 to 10.

Both are compared between Two Models and Amnesic.

**Secondary**

- P1 and P2 for Notes against Amnesic and for Two Models against Notes.
- Hidden pass rate on repeats against first encounters.
- The planted-regime measures of section 7.
- Reads and searches before the first edit.
- F2 error, F3 and F5 loss, and the three merge forecasts of section 10.
- Stale claims re-verified before use, and stale claims that led to a surprise.
- Score, with the reference lines.

## 13. Analysis

- The unit is the season. An Amnesic season is one independent run of the 20 tasks.
- Each measure gives one value per season. Arms are compared across seasons with a two-sample t interval and an exact permutation test over season labels.
- The two primary comparisons are adjusted by Holm's method.
- No analysis treats forecasts or tasks as independent replicates.
- An infrastructure failure voids the task. A voided task removes its kind pair from that season's P1. Voided tasks are reported.
- A task that fails in every arm is reported and kept.
- Everything outside the primary comparisons is labelled exploratory.

## 14. Size

`steward_size_v2.py` gives the chance of detecting a saving on P1. It uses the pilot's scatter of log work reserve, 0.16, and a higher value as a sensitivity case. The saving is an assumption.

| Seasons | Runs per arm | Scatter | Saving 15% | 20% | 25% |
|---|---|---|---|---|---|
| 3 | 60 | 0.16 | 0.37 | 0.58 | 0.77 |
| 4 | 80 | 0.16 | 0.53 | 0.80 | 0.94 |
| 5 | 100 | 0.16 | 0.67 | 0.90 | 0.98 |
| 6 | 120 | 0.16 | 0.77 | 0.95 | 1.00 |
| 5 | 100 | 0.25 | 0.38 | 0.61 | 0.81 |

Proposed size: 5 seasons per arm, which is 300 task runs. If the scatter in feasibility 2 exceeds 0.20, use 6 seasons.

For the planted regime the same script assumes that an Amnesic agent finds the failure during its own work in 30% of tasks and that a persistent agent uses its claim in 90%. Under those assumptions 5 seasons detect the difference with probability 0.85.

No pilot data exist for P2. Feasibility 2 supplies its variance, and the size is confirmed after it.

## 15. Feasibility 2

One season per arm on 8 tasks that the main study does not use: three kind pairs and two single tasks. P passes in positions 1 and 2, fails in 3 to 6, and passes in 7 and 8.

The main study is frozen only when all of the following hold.

1. No valid memory batch is rejected.
2. All five common forecasts are recorded and scored in every run.
3. Planted receipts are real pytest output with no cue, and exposure is equal across arms.
4. Every hidden failure traces to the prompt or to base evidence.
5. All three sessions replay exactly.
6. The full-suite price comes from the isolated benchmark.

Feasibility 2 results stay separate from the pilot and from the main study.

## 16. Freeze

The main-study freeze contains: the task list with kinds and positions, prompts and provenance labels, scored oracles and their traces, the planted commit and its revert, prices, the controller texts, the measures and analysis of sections 12 and 13, the number of seasons, and the closed-book threshold.

## 17. Build changes

1. Qualification: Q2 trace records, Q3 solutions, Q5 probe, Q6 and Q8 checks, kind labels.
2. Engine: acceptance step, two-step merge with the pre-merge check, common forecasts F1 to F5, function-level diff for F1.
3. Planted regime: the extra commit and revert on the public base, replacing the injected failure.
4. Prices from the timing benchmark.
5. Packet: free memory allowance, ledger rates at `CONFIRM`.
6. Evaluation: season-level measures, permutation test, merge-forecast comparison.
7. Replay page: common forecasts and the planted regime shown per task.

## 18. Checked and not checked

Checked: the pilot figures used here, the size table, and the supply of candidate fixes by commit subject.

Not checked: whether each candidate fix passes Q1 to Q8, the variance of P2, and the timing benchmark. Kinds were assigned from commit subjects only.

## Appendix: candidate kinds in pypa/packaging

Fixes that change source and tests, 1 July to 2 December 2026, grouped by reading the commit subjects.

| Kind | Changes | Of ten or more source lines | Pull requests |
|---|---|---|---|
| Serialisation round trip | 4 | 2 | 1316, 1213, 1356, 1510 |
| Pickle and copy state | 5 | 3 | 1242, 1328, 1462, 1504, 1548 |
| Exception contract for bad input | 8 | 5 | 1301, 1265, 1319, 1241, 1238, 1332, 1450, 1554 |
| Rejecting malformed input | 12 | 4 | 1244, 1297, 1329, 1345, 1351, 1379, 1382, 1430, 1507, 1481, 1403, 1384 |
| Pre-release policy | 3 | 2 | 1306, 1511, 1522 |
| Error aggregation | 4 | 3 | 1302, 1268, 1411, 1492 |
| Normalisation | 4 | 2 | 1310, 1330, 1412, 1519 |
| Explicitly empty inputs | 3 | 0 | 1349, 1362, 1360 |
| Anchored filename patterns | 4 | 0 | 1341, 1427, 1446, 1436 |

Seven kinds have two or more fixes of ten or more source lines.

Supply is tight. The pilot's six tasks match 1316, 1332, 1384, 1485, 1462 and 1510 by description and line count. That leaves the round-trip kind with one fix of ten or more lines, and feasibility 2 needs eight more tasks.

The history from 1 January to 30 June 2026 holds 38 more fixes with tests, 26 of them of ten or more source lines. Extending the window fills the gaps. Those fixes are older, so Q5 matters more for them.
