# ED1 calibration 002: working experiment-design loop

24 December 2026. One fresh paired case, used to qualify the live loop before
the twelve-case development run. It cannot establish comparative superiority.
All three episodes completed. No generation failed or lacked usage.

## What was fixed and held constant

This run used prompt `ed1-controller-v2`, adding the JSON marker missing from
the selector input in calibration 001. The provider validates that requirement
before submission. The model, effort, work limits, selection contract and
continuation rule were unchanged. Sixty-five relevant tests passed before the
development freeze. Source commit: `8a75d793ff1db7b6e49d4c015557d22fce500021`.

The OpenAI model was `gpt-5.4-2026-03-05`, with low reasoning for both designer
and selector. The supplied native PythonPDEVS model runs the workshop forward
under `fixed_rule_v1`. It does not return optimal-continuation action values.
The separate evaluator computes those only after the episode.

## The decision situation

Two machines share one technician. Setup and inspection occupy the technician;
processing and rework do not. A job holds its machine until it passes inspection.
First inspections fail independently with probability 0.3, after which rework
and a second inspection are required. The second inspection always passes.
Work in progress cannot be interrupted. Minimize total weighted tardiness.

| Job | Release | Setup | Process | Inspect | Rework | Due | Weight |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 4 | 3 | 2 | 1 | 1 | 15 | 5 |
| B | 1 | 3 | 5 | 1 | 3 | 22 | 1 |
| C | 1 | 1 | 4 | 1 | 1 | 12 | 1 |
| D | 1 | 3 | 3 | 1 | 3 | 10 | 1 |
| E | 2 | 2 | 2 | 1 | 3 | 18 | 5 |

Generator seed 6400001; actual-world stream 8400101; independent planning stream
9500101. All five first inspections happened to pass in the realized world.
Agents did not know that in advance. The initial optimal expected cost was
12.269; the supplied rule's exact expected cost was 13.0892. Its realized cost
on this particular world stream was 5.

## Results

| Measure | D: direct | F: fixed experiments | A: agent-designed experiments |
|---|---:|---:|---:|
| Completed episodes / assigned | 1/1 | 1/1 | 1/1 |
| Realized weighted tardiness | 4 | 5 | 5 |
| Sum of action regret at visited states | 0.251 | 0 | 0 |
| Optimal choices / scored choices | 7/8 | 9/9 | 9/9 |
| Selector calls | 8 | 9 | 9 |
| Designer calls | 0 | 0 | 15 |
| Model transitions | 0 | 3,496 | 3,496 |
| Simulator wall time, seconds | 0 | 1.884 | 1.659 |
| Active provider time, seconds | 204.440 | 83.095 | 180.761 |
| Estimated API cost, USD | 0.214253 | 0.190160 | 0.916760 |

All usage was returned: 380,815 input tokens and 24,609 output tokens including
reasoning, with no cached input reported. Total estimated API cost was
**$1.3211725**. This is a token-price estimate, not an invoice reconciliation.
Provider time includes polling; simulator wall time is separate. The operational
clock paused during deliberation, so these delays did not affect tardiness.

F and A made the same choices on this case. A used the same number of model
transitions and cost about 4.82 times as much in API usage as F. This case gives
no evidence of an advantage from adaptive experiment design. F's shorter
provider time than D is an observation worth testing across more cases, not a
stable speed estimate from one case.

## The consequential decision at minute 8

All arms started D at minute 1, A at minute 4, and inspected D at minute 7.
At minute 8 D had passed inspection and released its machine. A was processing
until minute 9. The technician was free. B, C and E were waiting to start.
Starting a job would lock the technician into setup and could delay inspection
of A. Waiting would preserve that technician capacity but defer other work.

D started C. F and A started E. The private evaluator gives:

| Next action | Expected remaining cost with optimal continuation | Expected remaining cost with supplied rule continuation |
|---|---:|---:|
| Start B | 19.103 | 19.103 |
| Start C | 9.724 | 10.885 |
| Start E | 9.473 | 10.136 |
| Wait | 11.956 | 13.587 |

These exact values were **not** shown to the agents. Both assisted arms instead
had bounded stochastic rollouts. They each completed four common replications
for every action at this decision; additional coverage was unequal because of
the transition cap. The completed-subset mean was 14 for starting C and 10.5
for starting E. The interface withheld a full requested-sample mean because
not all eight requested replications completed. These subset means are
descriptive, potentially censored simulation evidence, not exact values.

Choosing C cost 0.251 in optimal-continuation action regret. It nevertheless
produced a realized cost of 4 in the all-pass world, versus 5 after choosing E.
The ordering differs because expected-cost decisions hedge inspection failures
that did not occur in this realization. It would be incorrect to call D's
lower realized cost proof of a better expected policy, or F/A's zero sampled
action regret proof of a globally optimal LLM policy.

![Observed schedules for the three arms](schedule.svg)

The downstream completion times were:

| Job | Direct | Fixed / agent-designed |
|---|---:|---:|
| A | 10 | 11 |
| B | 24 | 22 |
| C | 14 | 17 |
| D | 8 | 8 |
| E | 15 | 13 |

Direct incurred 2 units for C and 2 for B. The assisted arms incurred 5 for C.

## What experiments the agent designed

A submitted nine accepted experiments: each compared all currently legal
actions under the unconditional failure law, with a completion horizon.
It requested four replications on the first decision and eight thereafter.
It requested job completion times in every experiment and event traces in four.
There were no accepted conditional experiments and no short-horizon experiments.

Its first four experiments exhausted the 512-transition budget. Later decisions
required less work to finish the requested paths, and the designer explicitly
stopped on five occasions. That is a working stopping mechanism, but it does
not establish that the stopping choices were optimal or information-efficient.

At minute 10 it attempted this condition list in one experiment:

```json
[
  {"job": "A", "first_inspection": "pass"},
  {"job": "A", "first_inspection": "fail"}
]
```

Conditions are conjunctive. One first inspection cannot both pass and fail.
The service rejected the request with `duplicate_or_contradictory_condition`,
without running a simulation or altering the live operation. The invalid
request consumed one design round. The next round submitted an unconditional
eight-replication comparison of inspecting A versus waiting. That ran, and the
third round stopped. The selector received only the accepted experiment.

This is an observed correction of an experiment request following validation.
It is **not** a model repair: the dynamics, failure law and prerequisites never
changed. It is also not a successful exploration of separate pass/fail scenarios.

## Predictions and limitations

D made five dated predictions: four confirmed and one expired at a subsequent
intervention. F and A each made five: four confirmed and one expired. Expired
predictions are not counted as errors. The agent chose what to predict, and
most predictions concerned immediate deterministic readiness; this is not a
predictive-validity estimate over a representative forecast set.

The live loop is qualified for the next development stage. It now tests the
agent's selection of model experiments followed by sequential action, rather
than receiving a solver's optimal action-value table. However, this calibration
does not demonstrate model building, structural maintenance, calibrated
experiment design, general intelligence, or a benefit from charging deliberation
to operational time. The correct model and continuation rule were supplied.

The twelve fresh development cases were frozen with these same settings before
their first API submission. Calibration cases are excluded from that comparison.
No additional calibration case was needed, and no prompts or budgets were tuned
to improve the observed performance.

## Evidence

The private `visible_records.json.gz` archive preserves requests, normalized
simulation results, visible responses, choices, predictions, costs and failures.
Its SHA-256 is in the public `metrics.json`; the public CSV files contain derived
audit metrics. The archive also contains private post-run optimal and fixed-rule
references. Those references never enter an agent input. Detailed archives are
retained privately and excluded from the GitHub tree. Hidden reasoning and
credentials are not archived.
