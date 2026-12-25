# L1: one LLM-built model, three operations

25 December 2026. Development pilot; one independent build lineage. Completed live OpenAI calls, not an offline scripted result.

## What this establishes

An LLM synthesized a reusable native PythonPDEVS dynamics core from a mechanism description and public examples. Its first artifact passed source review and behavioral admission, then remained unchanged while assisting the LLM through three fresh workshop operations and 33 nontrivial decisions. No model repair or rebuilding was required. It also matched an independent calendar evaluator on 890 held-out transition checks from 40 random episodes; those results were not fed back to the builder or selectors.

This is evidence of **construction and repeated use within a supplied interface**. It is not evidence of learning unknown laws, maintaining a changing mechanism, building the entire agent architecture, or establishing a general economic advantage.

## Design and implementation

All decision arms used `gpt-5.4-2026-03-05`, low reasoning, and a 4,096-output-token cap. The builder used the same model with medium reasoning and a 32,768-output-token cap. It received the public workshop specification, the L1 class interface, and nine public examples. It did not receive reference source, private solver values, hidden cases, or actual future outcomes.

- **D:** direct LLM reasoning with current typed state and persistent factual worksheet.
- **S:** LLM selection assisted by a supplied native PythonPDEVS model.
- **B:** LLM selection assisted by the independently generated and admitted dynamics core.
- **R:** previously tuned simple rule, evaluated separately as a reference.

S and B used the supplied fixed experiment design: up to eight paired replications per legal root, a completion horizon, 512 native transition credits per decision, and `fixed_rule_v1` continuation. The LLM did not design the experiments in this pilot. The continuation rule is also supplied; it is not a learned self-model of the LLM's later decisions. Legal-action enumeration, observation scheduling, norm evaluation, validation scaffolding and the simulation-query interface remained supplied.

Each operation began with fresh jobs and plant state. Mechanism code and the factual worksheet persisted. S and B received identical planning-seed assignments; all arms shared the same per-job actual-world outcomes within an operation. Planning and actual-world streams were separate. Deliberation did not advance the simulated clock. The model's source hash was bound to every B query and stayed unchanged throughout.

The generated source defines an autonomous atomic `Workshop(AtomicDEVS)`. `timeAdvance` finds the next committed completion or observation barrier. `intTransition` applies legal actions or processes simultaneous completions; helper functions called from transitions implement setup, processing, inspection, failure, rework and release. The constructor copies state and initializes control variables. It does not calculate a future schedule and replay it. This is an atomic model with empty external ports, not a coupled port network. The class runs through the existing native, metered PythonPDEVS simulator wrapper. Source review plus behavioral checks support this qualification; they are not a proof of correctness over every possible input.

## Operational results

Cost is realized weighted tardiness; smaller is better. “Failed” is not zero cost.

| Operation | Direct D | Supplied S | Built B | Rule R |
|---|---:|---:|---:|---:|
| 1 | Failed to commit | 0 | 0 | 0 |
| 2 | 61 | 48 | 48 | 50 |
| 3 | 8 | 15 | 8 | 8 |
| Completed | 2/3 | 3/3 | 3/3 | 3/3 |

The built arm beat direct reasoning on operation 2 and tied it on operation 3. It beat the rule on operation 2 by two cost units and tied it on the other two. These are three deliberately small development operations, not a reliable estimate of population benefit. There was no repetition of LLM choices or independent build replication.

The direct arm failed on its seventh decision in operation 1, at simulated minute 8. The response exhausted 4,096 output tokens and supplied no visible JSON. Its USD 0.06566 call charge and the failed assignment are retained. It was not retried or given a fallback. This makes the direct baseline a token-bounded competitor; a stronger direct setting remains a necessary comparison before broad capability claims.

## Where decisions differed

On operation 2, the arms first diverged at minute 8 in the same state. D chose `start:B`; B chose `start:A`. The separate post-run exact evaluator valued these actions at 36.78 and 26.94 respectively under optimal continuation, a 9.84 action-regret difference. These values were never shown to an agent. The realized terminal costs were 61 and 48; realized loss and expected action regret are distinct measures.

On operation 3, S and B first diverged at minute 5. S chose `start:D`; B chose `start:A`. The post-run exact values were 10.596 and 7.6764, a 2.9196 difference at that decision. The episode's summed action regrets were 3.0469 for S and 0.1273 for B. D also had summed action regret 0.1273 in that operation.

There is an important representation-budget confound. The generated model finishes an immediate action/barrier in one internal transition; the reference uses a separate observation-barrier transition. Consequently, B can simulate more paths for the same 512 transition credits. At the first operation-3 divergence:

- S completed three paired replications; its completed-subset means were 4.3333 for A and 4.0 for D.
- B completed four paired replications; its completed-subset means were 4.5 for A and 5.0 for D.
- All 16 shared complete action/replication paths had exactly equal terminal states and costs under the two models.

Those subset means are incomplete-sample diagnostics, not full eight-replication estimates. Both agents also saw truncation labels. The differing choices are consistent with differing sampled evidence, but do not prove a causal explanation of the LLM selection. B's advantage over S here is **not evidence of more accurate dynamics**. A follow-up should pair equal completed exogenous futures, or use a representation-independent work measure, while reporting actual wall time separately.

Across the three operations S executed 12,390 native transitions and completed 542 of 696 requested paths; B executed 10,393 and completed 613 of 712. Different downstream choices also changed later legal-root sets. B's total measured simulation wall time was 7.66 seconds versus S's 5.65, so fewer native transitions did not mean lower measured simulator wall time in this run.

## Construction, cost and latency

Construction succeeded with one generation: **USD 0.1708025**, 129.06 seconds of active API-call wall time, 3,413 input tokens and 10,818 output tokens. Source review took a separately recorded 40.43 seconds; public admission execution took about 0.009 seconds. There were no rejected model attempts and no mechanism patches.

| Arm | Decision API cost | Construction API cost | Total API cost | Summed active API-call seconds, including construction | Completed operations |
|---|---:|---:|---:|---:|---:|
| D | $0.675480 | — | $0.675480 | 649.73 | 2/3 |
| S | $0.668045 | Not charged | $0.668045 | 299.61 | 3/3 |
| B | $0.670473 | $0.170803 | $0.841275 | 434.28 | 3/3 |

Total usage was **USD 2.1848**, across 96 unique generations: 95 completed responses and one incomplete response. Usage was reported for all calls; unresolved reservations were zero. The earlier serial journal and copied per-arm journals are explicitly deduplicated in this count. The source-review work and simulation overhead are not included in the API-seconds column. These are sums of active call intervals, not the elapsed wall time of parallel execution or model-only compute time.

No API-dollar break-even was reached in these three operations. B's recurring API spend was almost the same as S's and did not undercut D enough to repay construction. The stronger preliminary signal is latency: model-assisted selection took less active API time. However, the failed D operation prevents a clean complete-stream economic comparison.

As a descriptive, completed-only comparison on operations 2 and 3, D used 432.71 active API seconds and USD 0.453525. B used 216.32 decision API seconds and USD 0.480463; adding all construction gives 345.38 API seconds and USD 0.651265, before separate review and simulator overhead. This is not a pre-registered break-even claim: it excludes the failed comparison and rests on only two operations. Repeated independent builds and longer complete streams are needed.

Standard short-context token prices were checked on 25 December: input USD 2.50/M, cached input USD 0.25/M, output USD 15/M, from [OpenAI's model page](https://developers.openai.com/api/docs/models/gpt-5.4). These are usage estimates, not a billing invoice.

## Execution amendments and audit

1. Before first admission, the harness was corrected to turn its internal tuple actions into JSON lists. The generated interface explicitly requires JSON-compatible lists. Generated source did not change, and no extra generation was requested. The original build freeze, corrected admission-source hash and amendment are retained. This was a harness correction, not an agent model repair.
2. After slow serial calls, the arms ran independently in parallel. Existing responses were copied by their original call ID, request hash and response ID. The known queued S response was retrieved, not regenerated. Ten existing operation-call records retained their identities. D's first-operation token failure had already occurred and remained terminal. Each arm had a USD 3 cap including its migrated calls; construction plus all arm ceilings was USD 9.1708025, below the USD 10 pilot cap. Prompts, states, seeds and artifacts were unchanged.

80 tests and six subtests passed, including native model execution, the JSON admission boundary, journal reuse, parallel state isolation and the previous ED1/workshop regressions. One third-party pytest deprecation warning remained. All credential-holding processes exited after the collection. No credential is stored in source or evidence files.

## Research implications and next experiment

This is a successful small **build-once/use-many feasibility demonstration**: a separately prompted LLM constructed genuine event dynamics, admission was required, and the frozen artifact supported repeated decisions. It supplies a concrete construction-time investment rather than assuming a free supplied model.

It does not yet establish dollar savings, robust decision superiority, autonomous choice of useful experiments, structural inference from surprises, or repair under non-stationarity. The maintained-model arm has not run. The operating state and action interface remain supplied, and the continuation rule remains an engineered proxy for future choices.

Next: replicate independent construction lineages over longer fresh streams; strengthen the direct comparator and fix equal-future comparisons; then introduce a controlled parameter shift followed by a missing prerequisite with observable evidence. Frozen, parameter-only and structural-revision arms should start from the same admitted artifact and preserve locked work. Record all failed builds, revisions and commitments, with quality-qualified cumulative cost/time comparisons.

## Evidence

- `built_model.py`: generated model, unchanged after construction.
- `admission.json`: hash-bound source review and public checks.
- `qualification_summary.json`: held-out diagnostic counts.
- `metrics.json`: per-operation cost, action-regret and API accounting.
- `audit.json`: unique-call audit, failure, artifact identity and query totals.
- `representation_budget_diagnostic.json`: the operation-3 common-state comparison.
- `amendment-001.json` and `parallel_execution.json`: recorded deviations.

Detailed visible-response journals, prompts, decisions, trajectories, private evaluator output and source snapshots are retained in the private evidence archive. No hidden model reasoning is included.
