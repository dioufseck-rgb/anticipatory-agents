# Matched E1 live development pilot

Audit: **passed**. Nine newly assigned low-effort episodes on the three previously observed high-effort calibration cases. This is descriptive development evidence.

| Arm | Completed | Mean pathwise action regret | Mean realized loss | API cost, all assignments | Mean episode seconds, completed |
|---|---:|---:|---:|---:|---:|
| Direct, high (historical) | 3/3 | 0.226033 | 18.000 | $3.357513 | 935.7 |
| Direct, low | 3/3 | 7.023133 | 25.000 | $0.695388 | 209.0 |
| Fixed model experiments, low | 3/3 | 0.973633 | 20.333 | $0.655285 | 97.9 |
| LLM-designed experiments, low | 3/3 | 0.973633 | 20.333 | $3.367203 | 219.6 |

New API cost: $4.717875; combined with high: $8.075387. Unknown-usage reservations: $0.000000.

F uses supplied native PythonPDEVS rollouts under fixed_rule_v1. A chooses actions, conditions, horizon and replication counts for its experiments. Exact action values appear only in this offline evaluator. All arms receive the same clean state, legal actions, rule description and factual worksheet. The model and continuation rule are supplied; no model construction or repair is tested.

The high arm ran first. Low D/F/A share the same model version, low reasoning and 32,768-token selector cap. API time is measured while simulation time is paused. Three case pairs do not establish general superiority or reliable equivalence. Failed and unstarted assignments remain in the denominator; displayed loss/regret means use completed episodes.

## Findings for the research goal

Fixed native-model experiments reduced mean pathwise action regret from 7.023 to
0.974 against the same low-effort direct LLM (86.1% lower on these three cases).
This was not uniform: the model arms were worse on case 0, better on cases 1 and
2, and most of the aggregate gain came from case 1.

High-effort direct reasoning remained more accurate (0.226 mean pathwise regret).
Fixed experiments took 97.9 seconds per episode versus 935.7 seconds for high
effort, an observed 9.55-fold speed difference, and cost $0.655 versus $3.358 over
three cases. This is a measured quality/time/cost trade-off, not a matched-quality
speed claim. Timing includes API queueing, retrieval and polling; the high arm
was collected earlier.

Agent-designed and fixed experiments produced identical physical action/event
sequences in all three cases. Agent design cost $3.367 versus $0.655 (5.14 times
as much), and took 219.6 versus 97.9 seconds per episode. No decision-quality gain
from experiment-design discretion was observed here.

Pathwise action regret sums the exact expected action gap at states visited on
one realized path. It is not an exact expected whole-policy regret. An action
with zero expected regret can still fare worse on one realized outcome stream.

## What the experiment designer actually did

A submitted 34 accepted queries, with zero rejected queries: 31 unconditional
and three conditional. It used 51 designer calls, explicitly stopped 17 times,
and skipped simulation at one decision. Every requested horizon was completion;
30 queries requested eight replications and four requested four. The supplied
fixed arm used 32 unconditional eight-replication queries.

There were two instructive uses of conditional scenarios. In case 0, a question
asked after the initial comparison had only 27 transition credits left and
obtained zero complete paired samples. The targeted question was valid, but its
remaining budget could not answer it. In case 2, the agent obtained eight
complete pairs under a failure condition and two under the complementary pass
condition. The preferred action reversed between those conditions, demonstrating
that the agent could ask a discriminating question. Its eventual committed action
still matched the fixed-experiment arm.

A used 13,115 native transition credits and F used 13,350. A obtained 531 complete,
15 truncated and 150 unstarted requested paths; F obtained 528, 14 and 178.
Truncated and unstarted paths remained explicit in model evidence; they were not
silently scored as complete zero-cost futures.

This advances the **Use** and **experiment-design feasibility** questions. It
supports neither a general advantage for adaptive experiment design nor model
construction, maintenance, model-clock anticipation or lifetime break-even.
Those require separate experiments. The model mechanism and continuation rule
in this pilot were both supplied. Three previously observed cases are too few
for a confirmation claim.

## Case results

| Case | Arm | Status | Realized loss | Pathwise action regret | Optimal / chosen | API dollars | Episode seconds |
|---:|---|---|---:|---:|---:|---:|---:|
| 0 | D | completed | 23.000 | 0.000000 | 12/12 | 0.263688 | 244.4 |
| 0 | F | completed | 25.000 | 2.920900 | 11/13 | 0.275800 | 130.1 |
| 0 | A | completed | 25.000 | 2.920900 | 11/13 | 1.270217 | 246.6 |
| 1 | D | completed | 30.000 | 20.669400 | 7/10 | 0.190088 | 170.0 |
| 1 | F | completed | 15.000 | 0.000000 | 9/9 | 0.178215 | 72.5 |
| 1 | A | completed | 15.000 | 0.000000 | 9/9 | 1.070405 | 190.9 |
| 2 | D | completed | 22.000 | 0.400000 | 10/11 | 0.241613 | 212.6 |
| 2 | F | completed | 21.000 | 0.000000 | 10/10 | 0.201270 | 91.1 |
| 2 | A | completed | 21.000 | 0.000000 | 10/10 | 1.026580 | 221.2 |

## Verification

The verifier reconstructs every submitted prompt from recorded outputs and native simulation replay, independently checks real event evolution using the calendar oracle, recomputes usage-priced cost, and privately scores committed decisions with the exact solver. It sends no network requests.

Checked 154 physical steps, 148 journaled calls, and 66 query-ledger entries.

The JSON verification contains all per-case contrasts and source/artifact hashes. Raw API journals remain local; this report includes no credentials or private reasoning.

## Reproduction and publication scope

- [Live pilot protocol](../../docs/E1_MATCHED_LIVE_PILOT.md)
- [Bounded runner](../../scripts/run_e1_matched_live.py)
- [Offline verifier](../../scripts/verify_e1_matched.py)
- [Query-design summary helper](../../scripts/summarize_e1_query_design.py)
- [Aggregate audit](PUBLIC_AUDIT.json)

Runtime: Python 3.12.16, PythonPDEVS 2.4.2, OpenAI SDK 3.76.1.

All nine new episodes completed, all 148 provider calls completed, and all usage
was recorded. The earlier high baseline adds three episodes and 31 calls:
12 episodes and 179 calls in the combined comparison. No raw live journals or
LLM outputs are included in this public report. The complete archive remains
locally at `results/e1-matched-calibration/live-001`.
