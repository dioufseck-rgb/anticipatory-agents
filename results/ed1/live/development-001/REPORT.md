# ED1: live experiment design for an anticipatory agent

**Development report, 24 December 2026.** Twelve fresh five-job cases, three
controllers per case, OpenAI `gpt-5.4-2026-03-05` with low reasoning. This is a
development pilot, not a preregistered confirmation study.

## 1. What the result supports

With a supplied native DEVS model, fixed simulation assistance reduced sampled
decision regret and decision-making time relative to direct LLM reasoning in
this set. Among the eleven cases completed by every arm, mean cumulative action
regret fell from **4.678 to 1.305**, and mean full episode wall time fell from
**206.1 to 110.6 seconds**. Mean API cost was almost unchanged: **$0.2069 versus
$0.2110**. One additional direct episode failed at its output cap; both assisted
arms completed all twelve.

Letting the LLM design its experiments added little here. It made some targeted
follow-ups, corrected rejected requests and sometimes bypassed simulation.
Nevertheless, its mean action-regret advantage over fixed experiments came from
one case, it used almost the same model work, and its total API cost was
**5.65 times higher**. These results do not establish an economic advantage for
the adaptive designer in this cheap-model setting.

The operational outcome result is weaker than the action-regret result. On the
eleven common completed cases, mean realized cost was 32.182 for direct
reasoning, 30.909 for fixed experiments and 31.182 for adaptive experiments.
The paired uncertainty intervals for these realized-cost differences include
zero. The supplied rule remained a strong reference.

This is now a sequential anticipatory-agent experiment: the agent queries
possible futures, commits an action, observes new events and chooses again.
It is not the earlier experiment that supplied an optimizer's optimal action
values. It still does **not** test model construction or mechanism repair.

## 2. Execution and provenance

The first calibration attempt failed because selector inputs lacked the JSON
marker required by API JSON-mode validation. That attempt is retained in
[calibration 001](../calibration-001/REPORT.md). A corrected fresh case completed
all three arms in [calibration 002](../calibration-002/REPORT.md).

The source and twelve development assignments were recorded in
[`development_freeze.json`](../development_freeze.json) before the first
development submission. Runtime source commit:
`8a75d793ff1db7b6e49d4c015557d22fce500021`.
The public freeze commit followed the start of execution; this is not a claim
of public preregistration. No performance-based prompt, model, cap or policy
changes were made during development. Analysis/reporting scripts were developed
separately and never entered controller inputs.

All 36 assignments reached a terminal status: **35 completed, one failed**.
There were **575 API submissions**, all with returned usage. One response was
incomplete; there were no uncertain submissions, generation retries or hidden
fallback actions in development. The credential-holding process was closed
after execution. No confirmation or robustness runs were made.

## 3. Architecture and DEVS qualification

The workshop has two machines and one shared technician. Setup and inspection
occupy the technician; processing and rework do not. A job retains its machine
until it passes inspection. First inspections fail independently with known
probability 0.3. Failure starts rework, followed by a separately requested second
inspection that always passes. Jobs have releases, due dates and lateness
weights. All work is non-preemptive. The norm is total weighted tardiness.

The actual environment and query service execute the supplied native
PythonPDEVS 2.4.2 `Workshop` model. It is an autonomous atomic DEVS whose state
contains both machines and the shared technician. It is not a claimed network
of port-coupled components. Starts, phase transitions, inspection failures,
rework and releases of capacity occur through native internal transitions.
The wrapper restores snapshots and chooses interventions; it does not calculate
a schedule beforehand and replay it through DEVS. The model layer had already
been checked against an independent calendar implementation.

At each nontrivial decision:

1. The environment supplies a settled, typed state and legal actions.
2. The controller gets that state, the last eight actual observations and its
   persistent worksheet, limited to 2,000 characters. The worksheet is instructed
   to contain factual notes; it is not a fully typed epistemic ledger.
3. F runs its predetermined experiments. A can request experiments or stop,
   using a separate designer context. D receives no experiments.
4. The model service runs read-only snapshot copies under independent planning
   randomness. It returns conditions, sampled trajectories, completion status,
   costs, remaining commitments and work accounting.
5. The same selector configuration chooses one legal action. Accepted experiment
   specifications and normalized results reach it; designer commentary and
   rejected free text do not.
6. The real operation advances to its next event. The agent receives the new
   state and can choose differently from the rehearsal's continuation rule.

The operational self-model represents locked machine/technician commitments.
Future dispatch in rehearsals follows the **supplied `fixed_rule_v1`**, not an
optimal policy and not an empirically learned prediction of this LLM's behavior.
That distinction matters: a correct world model does not make this continuation
assumption correct for every decision.

Exact dynamic programming is confined to the separate post-run evaluator.
It is not imported by the controller or supplied through a tool response.

## 4. Frozen comparison

| Setting | Value |
|---|---|
| D | Direct LLM reasoning with state, observations and worksheet |
| F | Common selector plus fixed, balanced, unconditional model experiments |
| A | Up to three LLM design rounds, then the common selector |
| Cases | Seeds 6500000–6500011; five jobs per case |
| Actual-world streams | 8500000–8500011, shared within each paired case |
| Planning streams | 9600000–9600011, independent of actual-world outcomes |
| Model and effort | `gpt-5.4-2026-03-05`, low reasoning throughout |
| Output caps | 2,048 designer tokens; 4,096 selector tokens, including reasoning |
| Model-work cap | 512 native transition evaluations per nontrivial decision |
| F experiment | All legal roots; eight paired replications; completion horizon |
| A choices | Roots, hypothetical failure conditions, horizon, replications, outputs and stopping |
| Continuation | Supplied fixed rule in both assisted arms |
| Deliberation | Actual simulated clock pauses; elapsed time measured separately |
| Execution order | Serial D, F, A for each case |

Forced actions bypass the LLM uniformly. F rotates root order using the frozen
case/decision index; it does not inspect action values to allocate computation.
Both assisted arms have the same maximum model work, but A incurs extra LLM
calls. This is not an equal-total-token comparison.

Truncated paths are labeled. Their accrued costs are not treated as terminal
costs. Full requested-sample means are withheld when requested paths do not all
finish. Common completed replication IDs allow paired comparisons, but
budget-dependent truncation can still affect which samples are available.

## 5. Measures and failure handling

For each committed, non-forced action, the private evaluator computes
`Q*(state, chosen action) - V*(state)` under the true workshop law. The report
sums these nonnegative action gaps along each observed trajectory. It is an
exact score of each chosen action **at the visited state**, assuming optimal
continuation for scoring. The trajectory sum remains sample-dependent; it is
not an exact expected cost of the entire LLM policy.

Realized weighted tardiness is reported separately. It uses one actual-world
inspection-outcome stream per case. Expected-cost rankings and realized outcomes
can differ even with paired world draws.

Direct reasoning failed in **case 11, at minute 8**, while choosing among
`start:A`, `start:B`, `start:D` and `inspect:C`. The response consumed its
4,096-token output cap and returned no final JSON decision. The episode stopped.
Its API cost is included; no terminal operating cost is assigned. Its partial
regret, 2.95934, is not used as if it were a completed-policy result.

Completion therefore remains **D 11/12, F 12/12, A 12/12**. The main three-way
performance table uses the same eleven completed cases for every arm. Those
comparisons condition on completion and cannot establish unconditional
performance of the failed direct policy. F versus A also has a complete
twelve-case comparison. No arbitrary failure penalty is invented.

## 6. Decision quality, outcome and speed

**Same eleven completed cases in all columns below:**

| Mean per case | D: direct | F: fixed experiments | A: agent-designed |
|---|---:|---:|---:|
| Cumulative action regret | 4.6777 | 1.3051 | 1.1964 |
| Realized weighted tardiness | 32.1818 | 30.9091 | 31.1818 |
| Full episode wall time, seconds | 206.124 | 110.556 | 252.187 |
| Active provider time, seconds | 194.961 | 96.841 | 216.335 |
| Estimated API cost, USD | 0.206856 | 0.210961 | 1.192058 |

F's mean sampled action regret was 72.1% lower and its full episode time 46.4%
shorter than D's. Its API cost was about 2.0% higher on those same cases. This
supports a speed/decision-quality benefit under the tested configuration, not
an API-dollar saving. Provider load and the fixed serial order were not controlled
as in a hardware microbenchmark.

F had lower action regret than D in five completed cases and tied in six.
A had lower action regret than D in six and tied in five. In realized cost,
F had three wins, six ties and two losses against D; A had three wins, five ties
and three losses. Different realized outcomes do not invalidate the conditional
action scores; they show why a single trajectory does not settle expected value.

Exploratory paired-case percentile bootstraps, 20,000 resamples:

| Difference, first arm minus second | Cases | Mean action-regret difference [95% interval] | Mean realized-cost difference [95% interval] |
|---|---:|---:|---:|
| F − D | 11 | −3.373 [−6.128, −0.910] | −1.273 [−6.455, 3.727] |
| A − D | 11 | −3.481 [−6.215, −1.091] | −1.000 [−6.182, 4.091] |
| A − F | 12 | −0.100 [−0.299, 0] | 0.250 [0, 0.750] |

These small-sample intervals condition on completion and the tested setup.
They do not account for a fresh repeat of every LLM episode, protocol selection,
or transfer to other domains. Cases, not individual decisions, are resampled.
The A-versus-F difference comes entirely from case 3.

![Every development case](case_results.svg)

The missing direct point in case 11 is an incomplete episode, not a zero cost
or zero regret.

### Every case

| Case | D realized cost | F realized cost | A realized cost | Supplied rule realized cost |
|---|---:|---:|---:|---:|
| 1 | 16 | 10 | 10 | 16 |
| 2 | 6 | 6 | 6 | 6 |
| 3 | 11 | 11 | 14 | 14 |
| 4 | 82 | 82 | 82 | 88 |
| 5 | 14 | 14 | 14 | 19 |
| 6 | 0 | 0 | 0 | 0 |
| 7 | 33 | 49 | 49 | 28 |
| 8 | 9 | 16 | 16 | 9 |
| 9 | 43 | 24 | 24 | 24 |
| 10 | 105 | 105 | 105 | 105 |
| 11 | Incomplete | 0 | 0 | 10 |
| 12 | 35 | 23 | 23 | 23 |

| Case | D action-regret sum | F action-regret sum | A action-regret sum |
|---|---:|---:|---:|
| 1 | 4.7664 | 0.1776 | 0.1776 |
| 2 | 0 | 0 | 0 |
| 3 | 1.1961 | 1.1961 | 0 |
| 4 | 1.63226 | 1.63226 | 1.63226 |
| 5 | 3.9875 | 3.9875 | 3.9875 |
| 6 | 0 | 0 | 0 |
| 7 | 11.3297 | 3.9129 | 3.9129 |
| 8 | 2.4339 | 0 | 0 |
| 9 | 15.8300 | 3.1805 | 3.1805 |
| 10 | 0 | 0 | 0 |
| 11 | Incomplete | 0 | 0 |
| 12 | 10.2783 | 0.2693 | 0.2693 |

The fixed rule's exact expected cost averaged 34.7377 across all twelve cases,
versus an exact optimal reference of 31.2754: 11.1% expected headroom on this
small set. Its realized mean was 28.5, versus 28.3333 for F and 28.5833 for A.
On the common eleven cases, the rule's realized mean was 30.1818, below all
three LLM arms. These realized results do not establish operational superiority
over the rule. The exact expected reference and observed trajectory costs are
different quantities and should not be compared as though they were the same.

## 7. Computation and accounting

**All twelve assigned cases, including the failed direct attempt:**

| Resource | D | F | A |
|---|---:|---:|---:|
| Selector submissions | 119 | 127 | 128 |
| Designer submissions | 0 | 0 | 201 |
| Input tokens | 185,435 | 690,245 | 5,054,254 |
| Output tokens, including reasoning | 130,893 | 53,945 | 112,561 |
| Model transitions | 0 | 51,428 | 51,086 |
| Query simulation wall time, seconds | 0 | 29.495 | 30.233 |
| Full episode wall time, seconds | 2,440.170 | 1,345.505 | 3,084.942 |
| Estimated API cost, USD | 2.426983 | 2.534788 | 14.324050 |

A saved only 342 model transitions, about 0.67%, relative to F. Its measured
query simulation time was slightly higher. Model-work credits are an information
constraint here, not a demonstrated expensive computational resource.

A's API bill divides into **$5.85089 for design** and **$8.47316 for selection**.
F's selectors cost $2.53479. Thus the extra cost was not just the added designer
calls: the adaptive selector also received much larger evidence packets.
A requested event traces in 69 of its 129 accepted experiments. The cost
breakdown is consistent with trace volume being a substantial expense, but a
controlled output-format ablation would be needed to isolate that effect.

Total development usage was 5,929,934 input tokens and 297,399 output tokens.
No cached-input tokens were reported. At the recorded standard price quote,
the estimate is **$19.28582**, against a $40 development ceiling. Construction,
maintenance, local CPU pricing and research labor are not included in API cost.

Calibration added $1.327675 of reported usage. A further $0.6390575 remains
reserved for the first calibration's rejected requests, which returned no
usage. Across the two authorized stages: **$20.613495 reported-usage estimate**,
**$21.2525525 including unresolved reservations**, below the combined $50 ceiling.
Reservations are not claimed invoice charges.

## 8. What the agent actually did as an experiment designer

There were 128 adaptive decisions, 201 designer calls, 129 accepted experiments,
two rejected requests and 70 explicit stop responses. Three decisions stopped
before any experiment. The counts reconcile: 129 accepted + 2 rejected + 70
stops = 201 calls.

- 125 accepted experiments were unconditional and four were failure-conditioned.
- 128 used a completion horizon; one used an eight-event horizon.
- 127 requested eight replications and two requested four.
- Only two accepted experiments restricted the roots to a strict subset of
  currently legal actions.
- Only one of the four conditional follow-ups produced completed paired
  terminal trajectories.

Broad unconditional comparisons can be sensible for a known expected-cost law.
Their prevalence is not itself an error. It does mean this experiment provides
limited evidence about selecting informative conditions or horizons.

### A relevant question with insufficient budget: case 8, minute 13

The agent first compared `start:A`, `start:E` and `wait`, using eight paired
completion-horizon replications. Mean sampled total costs were **14.125**, **14.25**
and **22.25**. This used **482 of 512** transition credits.

It then narrowed the comparison to starting A versus E, conditional on C failing
its first inspection, probability 0.3. That is a relevant question about a close
choice. But only **30 credits** remained. One A trajectory completed with cost
19; no E trajectory completed. There was **no completed paired comparison**.
The interface withheld terminal means for the incomplete requested samples.

The final selector chose A. The private evaluator later found A optimal at that
state, with expected remaining cost 14.1 versus 14.4 for E. The successful choice
does not make the follow-up a successful experiment. It supplied no paired
terminal evidence capable of resolving that comparison. This is a concrete
budget-allocation weakness: identify a useful question early enough to reserve
the work needed to answer it.

An earlier follow-up in the same case spent its remaining 20 credits and
completed neither alternative. In case 12, the agent shortened a conditional
follow-up to eight events and four replications, but still obtained no terminal
pair. Partial trajectories may carry useful state information; they cannot be
reported as terminal cost comparisons.

### A completed conditional follow-up: case 10, minute 21

The initial comparison of starting B and inspecting C returned mean total costs
**103.75** and **103.875**. It used 175 credits, leaving 337. The agent then
conditioned on C failing, compared the same alternatives, and completed all
eight pairs using another 224 credits. Conditional means were **111.0** and
**111.75**. It stopped with 113 credits left and chose to start B.

The conditional result supported the same ordering as the unconditional result.
F chose the same action. This demonstrates a completed scenario investigation,
not that it improved the decision. The displayed numbers include cost already
incurred; the evaluator's remaining-cost values exclude that common past cost.

### Rejection and correction

In cases 3 and 7, the designer put both “pass” and “fail” for the same first
inspection into a single conjunctive condition list. The validator rejected
both requests before simulation. Each consumed one design round. The agent
then submitted a valid unconditional comparison and continued.

This is correction of an invalid experiment request. It is **not** a structural
model repair: the mechanisms and readiness rules never changed.

## 9. Why neither assistance nor extra reasoning guarantees optimality

Case 1 exposes the continuation-policy issue. At minute 0, exact expected
remaining costs were:

| Root action | Supplied-rule continuation | Optimal continuation |
|---|---:|---:|
| Start B | 43.2930 | 30.7066 |
| Start D | 35.2930 | 30.8842 |
| Wait | 31.2154 | 30.8842 |

F and A chose to wait, which was best under the declared continuation rule but
not under optimal continuation. Their first action incurred a small regret of
0.1776. A perfectly accurate rollout of a supplied rule is not an optimal action
value and need not predict the LLM's actual later choices. The self-policy
assumption is a separate source of decision error from the world dynamics.

Case 3 is the only A-versus-F outcome difference. At minute 1, both requested the
same roots, eight replications and completion horizon. Their common completed
samples gave 40.4 for starting B and 40.6 for waiting. F started B; A waited.
A requested additional trace/completion outputs, while F used its fixed output
set. A's wait was optimal under the private exact reference, and its episode had
zero action regret. F and D accumulated 1.1961. Yet A's realized cost was 14,
compared with 11 for F and D.

That single case cannot isolate an advantage from adaptive question selection:
the initial experiments had the same roots, horizon, replications and sampled
cost comparison. Output detail and LLM response variation also differ. The result
supports measuring proposal, derivation, interpretation and selection separately.

## 10. Verification, limits and next research step

Sixty-five relevant tests passed before development. The separate reference
analysis was checked against nine scripted fixed-rule trajectories and the
existing regret evaluator. Frozen controller/kernel sources, assignments,
serialized-input boundaries, response IDs and cost totals were audited after
execution; see `audit.json`.

D/F/A emitted 86/89/98 optional predictions. Of these, 60/62/69 were confirmed;
the remaining 26/27/29 expired on an intervening action. None of the checked
predictions missed. These were self-selected, mostly immediate deterministic
readiness predictions, so this is not a representative forecast-accuracy test.

The main limits remain:

- Twelve synthetic cases and one world realization/LLM episode per arm per case.
  The direct failure makes completed-case comparisons conditional.
- A correct supplied dynamics model, clean state and known failure probability.
  No noisy report reconciliation, construction, parameter drift or structural repair.
- One model snapshot and low reasoning effort. A larger output cap or high-effort
  direct competitor could change both quality and resource use.
- Fixed-rule continuation, finite noisy samples and an artificial model-work cap.
  No learned self-policy model or terminal reserve problem is tested.
- Deliberation does not advance the operational clock. A latency penalty requires
  a new closed-loop intervention, not adding seconds retrospectively to these costs.
- No matched-total-token control and no measured deterministic selector replacing
  the LLM. The necessity of an LLM for final selection is not established.
- The designer was not given an explicit dollar price for every possible query
  or a conversion between API dollars and tardiness units. This is an evaluation
  of its bounded investigation procedure, not a proof about optimal cost-aware design.

The most defensible next step is to retain F as the strong use baseline and test
model construction/admission independently. For experiment-design research,
investigate whether the agent can allocate a first experiment so that a genuinely
discriminating follow-up can finish, with a fixed procedure allowed the same
resources. Do not weaken F to manufacture a design advantage. Structural
maintenance should then test changes evidenced by the real operation, preserve
in-flight commitments, and measure repair failures and deliberation time.

These are recommendations; no additional paid stage was run.

## Evidence and reproduction

Public files: this report, `metrics.json`, `cases.csv`, `decisions.csv`,
`queries.csv`, `calls.csv`, `paired_uncertainty.json`, `audit.json`, and the figure.
The detailed visible request/response and simulation records are retained in
the private evidence archive. Their compressed archive's SHA-256 is recorded
in `metrics.json`. Credentials and hidden reasoning traces are excluded.

The native runner and evaluator are in `studies/experiment_design_ed1`.
Post-run exports use `scripts/summarize_ed1_live.py`,
`scripts/evaluate_ed1_references.py` and `scripts/plot_ed1_results.py`.
The recorded price quote and runtime dependency inventory are retained beside
the freeze. Replaying archived decisions is different from generating fresh LLM
responses, which need not reproduce the same choices.
