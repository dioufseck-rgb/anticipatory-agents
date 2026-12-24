# B1: constructing and reusing a situated model

**Completed development pilot; descriptive evidence, not a confirmatory study.**

Model: `gpt-5.4-2026-03-05`. Builder reasoning: medium; actor reasoning: low. Three independent construction contexts; twelve paired cases per build; 144 episodes across four arms. 538 API attempts, 538 returned responses and 0 provider failures.

## Main findings

All three builders produced admitted predictors with 96/96 hidden traces correct. The built-model arm was optimal on 36/36 cases, compared with 34/36 for the worksheet and 26/36 for the supplied rule. The cost advantage over the worksheet comes from two waiting mistakes; the larger accounts for 83.5% of the regret gap.

Repeated use was 18.0% faster in aggregate. After charging all construction, however, built-model time was 945.69 seconds versus 900.13 seconds for the worksheet, or 5.1% longer. Only build 3 reached the joint time-and-cost break-even criterion, at case 11, and stayed there through case 12.

Source review found one transition-based atomic predictor and two precomputed schedule-replay networks. The single observed payback belongs to a replay implementation. Thus the pilot supports the feasibility of prompted construction and reuse of a correct specialized predictor, but does not establish reliable amortization or a benefit specific to mechanistic DEVS synthesis.

## What was constructed

The builder received a public scheduling mechanism description and six public checks. It generated Python source using PythonPDEVS 2.4.2, with at most three attempts. Accepted source was frozen before 96 hidden trajectory checks and the paired operational workload. The generated component predicted fixed-order completion trajectories. The harness supplied exhaustive order enumeration and the weighted-tardiness norm; the actor selected the next action. Construction of the planner, objective, or an autonomous decision to build was not tested.

| Component | Responsibility | Origin in this trial |
| --- | --- | --- |
| Mechanism contract | Known releases, durations, one worker, no preemption | Supplied research specification |
| Predictor source | Map a fixed order and current time to completion records | Fresh trial LLM builder; public-check repair allowed |
| DEVS engine | Own event timing and invoke model transitions | Pinned PythonPDEVS 2.4.2 |
| Search | Enumerate orders and legal next-action continuations | Supplied common harness |
| Norm | Compute weighted tardiness from trajectories | Supplied common harness |
| Actor | Select and commit the next action; retain a worksheet | Fresh LLM call at every decision |
| World and scoring | Execute the commitment; score its realized consequences | Native reference dynamics and separate analytical oracle |

“Supplied” identifies what the trial builder did not construct. The research harness and reference were developed with the coding assistant; this experiment does not assume that the user hand-authored the DEVS models. The experimental distinction is a frozen reusable harness versus fresh construction contexts that receive only the declared public inputs.

| Build | Attempts | Admitted | Construction seconds | Hidden traces correct |
| --- | --- | --- | --- | --- |
| 1 | 2 | True | 107.60 | 96/96 |
| 2 | 1 | True | 48.65 | 96/96 |
| 3 | 1 | True | 51.12 | 96/96 |

Construction seconds include failed attempts, API latency and public checks. Hidden diagnostic checks never fed back into construction.

## What the generated sources actually implement

The following review was conducted after each artifact was frozen. It was not an admission criterion applied retroactively, was never fed to the builder or actor, and did not change trial assignment. It is an assistant source review, not independent human certification.

| Build | Source classification | Formal scope |
| --- | --- | --- |
| 1 | transition_based_atomic_predictor | Autonomous atomic DEVS with empty external input/output sets; completion records are state observations. Fixed-order deterministic predictions only. |
| 2 | precomputed_schedule_devs_replay | The event-replay network is a valid DEVS construction, but the scheduling consequences are derived by an external recurrence. This is not clean evidence of mechanism synthesis within DEVS transitions. |
| 3 | precomputed_schedule_devs_replay | Valid autonomous DEVS replay network. The scheduling recurrence runs outside the transitions, so this is not clean evidence of synthesis of the scheduling mechanisms within DEVS. |

**Build 1.** The constructor initializes only the next completion. intTransition records that completion, advances the index/clock, and calculates the next time advance. Simulator.simulate drives those transitions. The wrapper reads the terminal completion ledger. There are no intercomponent ports in the accepted revision.

**Build 2.** _build_schedule iterates through the whole order, calculating all start/finish times before PredictionRoot or Simulator is constructed. OrderPredictor then emits those records at their precomputed offsets; the collector receives proper Parallel DEVS bags.

**Build 3.** _build_plan computes all completion records and inter-completion gaps before PredictionModel and Simulator are constructed. FixedOrderWorker emits the precomputed records using those gaps; its internal transition only increments the index. The collector receives proper Parallel DEVS message bags.

Numerical admission and native-simulator execution do not by themselves establish that the scheduling mechanisms were synthesized inside DEVS transitions. A source that first computes a whole schedule and then replays it can pass both checks. It remains in the assigned built arm, but does not support the same mechanistic claim as a transition-based predictor. The research question about constructing a useful specialized predictor and the question about DEVS mechanistic conformance must therefore be reported separately.

### The first construction failure and repair

Build 1 initially produced a coupled predictor whose output function returned a dictionary as the port value. Parallel DEVS expects a message list. The public check rejected that attempt and returned a generic ValueError; a separate post hoc isolated replay identified the resulting collector TypeError. That diagnostic was not given to the builder. Its second attempt replaced the source/collector arrangement with an autonomous atomic predictor, recording completions in internal transitions and exposing the terminal state through the wrapper. This was construction-time repair from public feedback, not repair of a model during an ongoing operation. Both attempts and their time are retained.

## Operational decisions

| Arm | Episodes | Mean cost | Mean regret | Optimal episodes | Valid commits |
| --- | --- | --- | --- | --- | --- |
| worksheet | 36 | 2.819 | 1.597 | 34/36 | 178/178 |
| built | 36 | 1.222 | 0.000 | 36/36 | 178/178 |
| reference | 36 | 1.222 | 0.000 | 36/36 | 178/178 |
| rule | 36 | 4.097 | 2.875 | 26/36 | 168/168 |

| Arm | Forced decisions | Optimal consequential commits | Mean seconds/decision | Median seconds/decision |
| --- | --- | --- | --- | --- |
| worksheet | 57 | 119/121 | 5.057 | 4.383 |
| built | 59 | 119/119 | 4.148 | 3.549 |
| reference | 59 | 119/119 | 4.068 | 3.586 |
| rule | 60 | 97/108 | 0.000 | 0.000 |

| Arm versus worksheet | Lower cost | Equal cost | Higher cost |
| --- | --- | --- | --- |
| built | 2 | 34 | 0 |
| reference | 2 | 34 | 0 |
| rule | 1 | 26 | 9 |

| Predictor arm | Exact action-value tables | Total tables |
| --- | --- | --- |
| built | 178 | 178 |
| reference | 178 | 178 |

All assigned decisions remain in denominators. Invalid commits execute the supplied dispatch fallback and do not count as optimal successful commits. A failed build or query removes predictive assistance for that decision; the actor continues with its worksheet. Cases were not filtered for headroom: 25 of the 36 generated cases have zero optimal cost, and the supplied rule is optimal on 26.

## Did construction repay its time?

| Build | Worksheet use seconds | Build + use seconds | Worksheet cost | Built cost | First crossing (cases) | Sustained crossing (cases) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 305.16 | 351.56 | 67.50 | 19.50 | None | None |
| 2 | 303.15 | 315.43 | 10.50 | 10.50 | None | None |
| 3 | 291.82 | 278.71 | 23.50 | 14.00 | 11 | 11 |

A crossing requires both lower cumulative computation time and no higher cumulative operational cost, for an admitted build. The sustained crossing must remain true through the rest of the observed workload. None means it was not reached; no extrapolation is applied. Decision counts at each crossing and every cumulative point are in audit.json.

| Arm | Total use seconds | Predictor + enumeration seconds | Query failures |
| --- | --- | --- | --- |
| worksheet | 900.13 | 0.00 | 0 |
| built | 738.32 | 17.96 | 0 |
| reference | 724.17 | 18.13 | 0 |
| rule | 0.01 | 0.00 | 0 |

| Arm | Mean consequential decision seconds | Mean forced decision seconds |
| --- | --- | --- |
| worksheet | 6.206 | 2.617 |
| built | 4.939 | 2.553 |
| reference | 4.788 | 2.618 |
| rule | 0.000 | 0.000 |

These are measured wall times from serial API calls, with arm order shuffled within cases. They include request and service latency, not just computational work performed by the language model. Different action sequences can also create different numbers of decisions. Time differences alone do not identify the cognitive reason for a speed gain.

## Accounting, execution and limits

API input tokens: 376,218; output tokens (including billed reasoning): 147,692; cached input: 1,408. No dollar price table was frozen, so no monetary total is asserted. Unknown failed-request charges are not imputed.

| Phase / arm | Input tokens | Output tokens | Cached input |
| --- | --- | --- | --- |
| worksheet | 123712 | 54347 | 0 |
| built | 122393 | 39648 | 0 |
| reference | 122606 | 38901 | 0 |
| rule | 0 | 0 | 0 |
| All construction | 7507 | 14796 | 1408 |

Full experiment elapsed time, including research overhead: 2574.58 seconds. Cached input is a subset of input tokens; do not add it again. Output usage includes billed reasoning tokens even though no hidden reasoning text is requested or retained.

Use time includes enumeration, isolated-process startup, native simulation, norm evaluation and actor latency. Evaluator-only diagnostics, exact regret scoring and physical execution are outside this clock. Deliberation does not advance the operational clock. The supplied reference arm does not pay construction cost; it is a reference, not an end-to-end cost competitor.

The hosted attempt stopped before inference because no repository secret was configured. The first local attempt stopped during SDK initialization before inference because the proxy dependency was missing. Both are infrastructure preflights, not discarded model observations. The live sample uses the documented bubblewrap/seccomp runtime amendment. The controller held the credential in process memory; generated models had no network, credential environment, or evaluator/repository mounts.

This is prompted construction from supplied, correct mechanisms in one small deterministic family. No unannounced changes, empirical mechanism discovery, sparse structural maintenance, or real-world validity were tested. Three builders do not establish a general construction success rate. The trials measure construction plus use within substantial supplied scaffolding. Full source inspection remains necessary for publication-level claims of DEVS conformance.

The builder uses medium reasoning and all actors use low reasoning. This is not a comparison with the strongest available direct-reasoning configuration. The continuation evaluator assumes an optimal fixed order; it does not predict the actual actor's later tendencies. Resources and completed work are explicit state, but a learned model of the agent's own future policy is not tested.

The relevant intelligence claim is limited: a prompted general LLM can produce a reusable, narrowly scoped computational artifact, and its value can be measured after charging construction. This does not establish an AGI capability boundary or demonstrate that a dynamic formalism is necessary for these deterministic predictions. A formula-based predictor could implement the same fixed-order map; the second build illustrates that distinction.

## Reproducibility

Frozen local Git commit: `8c79859247b8e6c3e43e322de5395581cba427f4`. Runtime fingerprint: `bwrap:e4659bb00d3b3ebf313d306596aca889de3bf9b351be08dcc684a73289ba6328`. Python 3.12.16; PythonPDEVS 2.4.2; OpenAI SDK 3.76.1.

The frozen local commit has tree `f985fa1b8d49f47a709124ef24c6eca10fbc74a7`, identical to the published pre-run commit `6ce051db701d23cc4b335b3011d310417845589e`. Their commit identities differ because the remote mirror was created through the repository API; the source contents are identical. Later report commits do not replace the frozen experimental source.

The record archive contains source freezes, every build attempt, public and hidden checks, per-request journals, and per-decision records. The independent report audit checks all frozen hashes, recomputes realized costs, verifies action values with a separate Bellman recursion, checks the telescoping regret identity, reconciles request records, confirms paired jobs, and reconstructs break-even curves.

See the [source specification and review](../../../docs/MODEL_BUILD_B1_SOURCE_REVIEW.md), [machine-readable audit](audit.json), [episode table](episodes.csv), [decision table](decisions.csv), and [full records archive](B1_Pilot_Records_20261223.zip).

## A consequential sequence: post hoc selection

This example is selected after collection as the worksheet decision with the largest absolute regret; it is not a representative-case estimate.

Case `rep-0/case-10/worksheet`, decision 1. The worksheet actor chose `wait` at minute 2, adding 48.000 cost units of regret. Across the entire worksheet arm, 2 suboptimal decisions contribute 57.500 regret; this one contributes 83.5%.

| Job | Release | Duration | Due | Weight |
| --- | --- | --- | --- | --- |
| A | 0 | 2.5 | 7.5 | 2 |
| B | 2 | 2.0 | 4.0 | 5 |
| C | 2 | 2.0 | 9.0 | 2 |
| D | 7 | 3.0 | 13.0 | 2 |

| Next action | Exact remaining cost |
| --- | --- |
| start:A | 12.500 |
| start:B | 0.000 |
| start:C | 12.000 |
| wait | 48.000 |

| Decision | Time before | Chosen action | Time after | Added regret |
| --- | --- | --- | --- | --- |
| 0 | 0.0 | wait | 2 | 0.000 |
| 1 | 2 | wait | 7 | 48.000 |
| 2 | 7 | start:B | 9.0 | 0.000 |
| 3 | 9.0 | start:C | 11.0 | 0.000 |
| 4 | 11.0 | start:A | 13.5 | 0.000 |
| 5 | 13.5 | start:D | 16.5 | 0.000 |

**Matched built-model episode**

| Decision | Time before | Chosen action | Time after | Added regret |
| --- | --- | --- | --- | --- |
| 0 | 0.0 | wait | 2 | 0.000 |
| 1 | 2 | start:B | 4.0 | 0.000 |
| 2 | 4.0 | start:A | 6.5 | 0.000 |
| 3 | 6.5 | start:C | 8.5 | 0.000 |
| 4 | 8.5 | start:D | 11.5 | 0.000 |

Worksheet cost: 48.000; built-model cost: 0.000; exact optimum: 0.000.

These are recorded commitments and independently scored consequences. They do not reveal the actor's hidden reasoning. The matching built-model episode and its supplied prediction values are retained in the raw records.
