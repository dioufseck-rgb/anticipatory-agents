# ED1: Designing experiments for an anticipatory agent

24 December 2026. Development protocol v0.1, with live calibration and source-freeze records. Not preregistered confirmation.

Implementation update: the native query service, fixed continuation adapter,
shared work/round limits and balanced fixed experiments are implemented in
[`studies/experiment_design_ed1`](studies/experiment_design_ed1/README.md).
See the [model-layer qualification](results/ed1/offline/REPORT.md) and
[closed-loop integration report](results/ed1/integration/REPORT.md). The bounded
designer, common selector, native sequential runner and journaled OpenAI adapter
are implemented and exercised with scripted responses. Corrected live calibration
completed all three episodes after the first attempt exposed a JSON-input defect.
The [calibration report](results/ed1/live/calibration-002/REPORT.md) separates
working request construction from evidence of experiment-design competence.
The twelve-case development set was [frozen](results/ed1/live/development_freeze.json)
and has completed with the corrected source: 35 completed episodes and one
direct-arm output-cap failure. The [development report](results/ed1/live/development-001/REPORT.md)
separates sampled action regret, realized cost, latency and investigation expense.
The protocol below records the design; the report records its results.

## 1. Research question and scope

Given a current situation and a correct executable model, can an LLM choose useful model experiments: what alternatives to compare, under which conditions, for how long, and when to stop investigating?

Distinguish experiment-design competence from whether that competence is worth its computational cost. Reducing simulator queries alone is insufficient if additional LLM calls cost more than the saved work.

ED1 holds model construction, model correctness, the objective and the continuation policy fixed. It returns to sequential operation: the agent experiments, commits one action, observes the next events, and decides again. It does not receive globally optimal action values. Model construction and structural repair follow in later experiments.

## 2. Existing assets and missing components

Base: research/model-build-b2 at 621868c75b0efdbc9670019189d4a57dfaa4eda4.

Reuse:
- The two-machine, one-technician workshop and its inspection/rework rules.
- The supplied native PythonPDEVS 2.4.2 reference and independent calendar oracle.
- State restoration, non-preemptive commitments and admission checks.
- The exact dynamic-programming evaluator strictly outside the controller.

The existing studies/workshop_b2/tree.py is an engineering explorer. Its truncated leaves have no value, and it is not yet a decision interface. Do not silently rank partial-path accumulated costs as full future costs.

Required additions: an experiment contract, model-query wrapper, explicit continuation adapter, work counter, balanced fixed experiment procedure, LLM experiment designer, common final selector, query/result ledger and offline audit.

An optimization model could implement an experiment tool in another domain. The research claim concerns designing useful investigations, not the exclusive value of a simulation formalism.

## 3. Closed-loop architecture

At each nontrivial decision:

1. The environment delivers a settled observation. The harness establishes a snapshot ID, legal actions and locked commitments.
2. The fixed procedure or LLM designer specifies model experiments.
3. A read-only model service executes those experiments on snapshot copies. The real operation is not modified.
4. A common LLM selector receives the current situation and normalized experiment results.
5. The selector commits one legal action. Actual events and inspection outcomes then advance the operation.
6. Predictions and conditions are retained. Experiments from an older snapshot are marked stale when the situation changes.

Forced actions need no LLM call, consistently across arms. The simulated operating clock pauses during deliberation in ED1. Measure deliberation separately; charging it to operational time is a later intervention, not a retrospective adjustment.

A query result is evidence conditional on its stated conditions and future policy. It is not a promise that the agent must subsequently follow that policy.

## 4. Experimental arms

| Arm | Available investigation | Final action selection |
|---|---|---|
| D: Direct | Typed state, legal actions and persistent worksheet; no model queries | Common selector configuration |
| F: Fixed experiments | Balanced, predetermined experiments under the model-work cap | Same selector configuration |
| A: Agent-designed experiments | Up to three adaptive experiment rounds under the same model-work cap | Same selector configuration |

Use the same OpenAI model and reasoning effort for all final selectors. Proposed initial setting: gpt-5.4-2026-03-05, low reasoning. Do not substitute a different model without an explicit protocol version.

The adaptive designer has a separate context. Pass only experiment specifications and standardized results to the final selector, not a designer recommendation or free-form persuasive explanation. Keep designer annotations for audit separately. This isolates the usefulness of the experiments from an extra agent advising the selector.

Both assisted arms have the same maximum model-work budget and result format. Do not pad F with useless LLM calls to equalize expenditure. Charge A for its design calls and report actual total computation and API cost. Equal maximum resources do not imply equal resources consumed. The primary comparison measures the whole design procedure, including its extra deliberation. A claim of superiority at strictly equal LLM-token expenditure would require an additional matched-total-token control.

References, not controller inputs:
- Full evaluation under the declared continuation policy: an information reference for these model experiments.
- Exact dynamic programming with optimal continuation: an optimal-decision reference.
- The supplied fixed dispatch rule.

These references are distinct. A rollout under a fixed rule is not an optimal-continuation value.

## 5. Experiment contract

The adjacent ED1_EXPERIMENT_CONTRACT.schema.json describes the request shape. Each request identifies:

- The model version and exact current snapshot.
- A comparison of candidate actions, or a diagnostic scenario for one action.
- Any conditions imposed on unresolved first-inspection outcomes.
- The explicitly declared continuation policy.
- A horizon in future event epochs or until all jobs finish.
- The number of paired stochastic replications.
- Requested outputs. Whether to investigate again is a later designer decision within the remaining round budget.

The norm stays fixed: total weighted tardiness. The designer cannot change the objective to make its preferred action look attractive.

For ED1, continuation_policy is fixed_rule_v1 in both assisted arms, using the same supplied rule implementation and parameters. Choosing among continuation policies, or predicting the agent's actual future policy, is a subsequent ablation. The field is mandatory even though its value is fixed.

Example question, not a predicted result:
"Compare inspecting A with starting B. Keep all in-flight work fixed. Evaluate the unconditional law, then investigate whether A failing its first inspection changes the comparison. Follow the same continuation rule afterward. Stop at completion, or explicitly identify any truncated paths."

Conditions are hypothetical. Simulating "A fails" does not reveal A's actual future result. Under the known independent failure law, return the probability mass of a condition separately from outcomes conditional on it. Never present a selected adverse scenario as an unconditional expected forecast.

## 6. Query semantics and budgets

Proposed engineering defaults, to be calibrated offline before any live protocol freeze:

- Five jobs and known first-inspection failure probability 0.3.
- 512 logical model-transition evaluations per decision.
- A secondary 128-transition setting to expose budget sensitivity; not an extra primary claim.
- Up to three designer rounds, followed by one final selector call.
- Designer output cap: 2,048 tokens per round; selector cap: 4,096 tokens.
- Replications per requested comparison: 1, 2, 4 or 8.
- Horizons: 2, 4 or 8 future event epochs, or completion.

Count action commits, zero-time internal transitions, completion transitions and observation-barrier transitions toward model work. Log both native simulator invocations and transition counts. An event horizon counts distinct future event times, including releases; a simultaneous completion bag is one event epoch. A model-work counter is not a count of tool-call messages.

Use common random numbers across compared root actions: assign each unresolved job a latent inspection draw within a planning replication. Draws come from a harness-owned planning stream, never the operation's hidden outcome stream. The designer may choose the number of replications, not favorable seeds. Conditional experiments fix only their declared unresolved outcomes and use the same independent draws for other jobs.

The work cap is enforced inside execution. An exhausted trajectory is returned as truncated, with its final snapshot, completed-job cost and remaining commitments. Its partial cost is not included in a mean terminal-cost estimate. Return completed and truncated counts by action. Never silently fill a tail with the exact solver or assume unfinished work costs zero.

Repeated requests consume logical work credits even if implementation caching reduces actual CPU time. Record actual execution time separately. Previously returned results for the same snapshot remain visible without requiring another query.

With this cheap workshop model, exhaustive computation may already be affordable. The cap is initially an experimental information constraint, not evidence of an operational scarcity. Include an offline ample-budget reference. If exhaustive fixed experiments are cheap and adequate, that is a valid reason to prefer them.

## 7. Fixed experiment procedure

Freeze F before viewing live LLM outcomes.

F evaluates all legal root actions with the unconditional failure law and the fixed continuation policy, aiming for completion. Allocate replications in rounds: one to each action before giving any action a second. Rotate the initial action order by a predetermined case/decision schedule independent of action values. Respect the same transition cap.

Return the same per-trajectory and summary fields used for A. Report unequal coverage if budget exhaustion truncates the final round. Do not use hidden optimal values to select which actions or conditions F explores.

The final selector can still choose a legal action that was not fully explored, using the visible state and its reasoning. Neither arm receives a hidden recommendation from the evaluator.

## 8. Response contract and admission

Each result must identify:
- Query, snapshot and model versions.
- Root action, scenario conditions, continuation policy and horizon.
- Planning replication IDs and conditional probability mass, when defined.
- Time-stamped phase changes, resource occupancy, readiness and job completions.
- Accumulated cost and terminal total cost only when genuinely terminal.
- Completed/truncated status, remaining commitments and work used.
- Sampling scope and dispersion where meaningful; no confidence claim from a single path.

Reject stale snapshots, illegal root actions, contradictory conditions, conditions overwriting already observed outcomes, unsupported policies, invalid horizons and requests outside the remaining budget.

An invalid request consumes a designer round and is logged, but cannot mutate the model or operation. The designer may correct it within the remaining round budget using validation feedback that contains no hidden action values.

Preserve active work and absolute deadlines in every branch. A request must not reset processing, release a held machine, preempt a task or change a past observation.

The native engine owns state evolution. The wrapper may select scenarios and schedule interventions; it must not compute a schedule outside DEVS and replay it.

Test favorable and adverse outcomes, simultaneous events, in-flight restoration, input immutability, clock reversal, budget exhaustion, invalid requests and the separation of planning randomness from real outcomes.

## 9. What to measure

Primary:
- Final controller action regret, scored by the private exact evaluator along sampled trajectories.
- Paired realized workshop cost, reported separately.

Efficiency:
- Logical model work, native calls and CPU time.
- All designer and selector tokens, API costs and latency.
- Failed requests, invalid experiments, incomplete answers and unavailable actions.
- Actual expenditure, not just a shared maximum budget.

Diagnostics:
- Coverage of relevant action alternatives.
- Whether the experiments expose conditions that change rankings.
- Whether partial horizons omit consequential commitments.
- Whether the agent distinguishes conditional scenarios from unconditional expectations.
- How results change the next experiment or committed action.
- Whether it stops after evidence is sufficient for its stated decision criterion.

Ranking changes are diagnostics, not an answer key. A rare conditional flip may be irrelevant to the expected-cost decision. Do not reward examining every possible branch.

Keep the exact evaluator, reference rankings, future inspection outcomes and diagnostic labels out of all controller prompts and tool responses. Audit serialized requests, not just template text.

## 10. Prediction checking

Record a small set of dated, externally checkable predictions with each commitment. A forecast of a future action is conditional on the declared continuation policy, not a commitment.

Check dynamics predictions only over intervals with matching interventions. If the agent replans and chooses a different future action, do not score the resulting divergence as a model error. Expire or reissue forecasts at the next intervention; alternatively replay the actual action sequence for a separate model-validity check.

This prevents policy changes from masquerading as evidence that the world model is wrong.

## 11. Sequence and gates

1. Implement the query wrapper and offline audit.
2. Run deterministic engineering fixtures and generated counterfactual comparisons against the independent oracle.
3. Check fixed experiments at several work caps and the ample-budget reference. Establish what information the cap removes; do not assume design headroom exists.
4. Run one small live calibration only after recording model, prompts, token/work caps, failure handling and an explicit paid-run spending ceiling.
5. Freeze a separate development set. Proposed size: twelve paired episodes per arm, with fresh seeds distinct from prior Use cases.
6. Use a new, independently frozen set for any confirmatory study.

A successful design study needs improved decisions under a constrained model budget, or comparable decisions with lower total cost. Fewer simulator transitions accompanied by substantially higher LLM expenditure is not automatically an efficiency gain.

If F already captures the useful information cheaply, narrow the claim or move to a setting with a justified investigation constraint. Do not manufacture a win by weakening F after seeing results.

The user separately authorized ED1 calibration up to $10 and development up to $40, $50 combined. This is recorded in `studies/experiment_design_ed1/approved_stages.json`. Confirmation and robustness remain outside that authorization.

## 12. Failure handling and evidence

Before starting paid runs, implement response-ID journaling and recovery as a first-class path. No automatic generation retries after uncertain submissions. Retrieve known pending responses before buying another generation.

A known terminal provider rejection ends that episode without rephrasing or resubmission; continue unrelated assignments. Retain failures in assignment denominators. Unknown submission outcomes halt new work until reconciled.

Save frozen assignments, model/prompt/source versions, experiment requests and responses, budgets, decision records, prediction checks, failures and all amendments. Do not archive credentials or hidden reasoning traces.

## 13. Subsequent studies

ED2: let the designer vary continuation policies and choose targeted real-world observations; charge information-acquisition cost and respect observability.

Build: replace the supplied model with an independently constructed model while keeping this experiment interface and evaluator fixed.

Maintain: introduce parameter drift and then a missing structural prerequisite. Test whether the agent designs a discriminating experiment, distinguishes noise from misspecification, and admits a repair while preserving active commitments.

Status: the executable query layer, fixed procedure and closed-loop orchestration
passed offline checks, corrected live calibration and twelve-case development.
Live LLM-designed requests, validation feedback, stopping and sequential action
selection have been observed. Fixed assistance improved sampled action regret
and episode time versus direct reasoning on common completed cases. Adaptive
design added little at higher cost; general operational superiority and
model-building/maintenance claims remain unestablished.
Offline and calibration cases are development diagnostics, not preregistered
or confirmatory evidence.
