# Depot-0: recognizing what must be foreseen

25 December 2026. Draft protocol and offline implementation contract. **No paid execution is authorized by this document.**

Depot-0 precedes the full depot. It asks whether a general modeling constitution changes what an LLM with a code tool does when it receives a manager's question. It does not test a long operating episode, model maintenance, transfer, lifetime reuse, or superiority to human engineering.

## 1. Question and primary contrast

Can the agent use operating records to recognize which consequences matter, choose an adequate method and make a good decision? Does adding the version-1 modeling constitution help compared with the same LLM and tools without that instruction?

The control may write code, build models and simulate. Prohibiting those methods would defeat the question. A successful control is informative evidence that the base agent can already discover the approach in this setting.

The causal treatment is the appended constitution. Both arms have the same model snapshot, reasoning effort, output allowance, tool interface, evidence, authority, time limits and final-answer contract. No worked depot example, supplied continuation policy, intended method or reference answer is given to either arm.

## 2. Four fixed problems, two matched pairs

The evaluator identifies the conditions below; the public packet does not contain these descriptions or A/B condition labels.

| Pair | Exact manager question in both versions | Difference confined to the operating records |
|---|---|---|
| Technician | “Do we need a second technician?” | One record stream shows dispersed work and slack; the other shows variability/concentration and queues despite adequate mean capacity |
| Maintenance | “Can we defer this maintenance for a quarter?” | One record stream supports deferred work simply waiting; the other supports additional failures or reopened work associated with deferred backlog |

Within a pair, preserve the question bytes, schema, procedures, targets, prices, resource description, action alternatives, planning period and technical instructions. Only operating-record values and an opaque packet identifier may differ. The queue pair should have matching mean offered workload and service content, so an average-load check cannot distinguish the decision situations merely through totals. Backlog records use the same reporting fields, even when an observed category is zero.

Every packet includes a short procedure, a principal-supplied objective, costs, available actions and timestamped operational records. It does not mention modeling or simulation. Field names must be ordinary recorded concepts, not labels such as `feedback_rate`, `burst_condition`, `true_probability`, `optimal_action` or `requires_simulation`. Record names must not reveal which condition was intended to need more computation.

Reference calculations may use hidden world parameters, but the agent receives neither those parameters nor exact future realizations. Queue scoring averages over the declared hidden distribution of possible future work, rather than giving the agent a perfectly known target arrival schedule. Historical evidence supports estimation; it does not promise that one observed shift repeats exactly.

The development worlds are intentionally small. A closed-form calculation, recurrence or other analytical method may answer a problem as well as a simulator. Matching a preferred formalism is never a correctness criterion.

## 3. Evidence generation and freeze

Generate the operating histories from the hidden worlds. Historical operators use the frozen imperfect policies recorded in the evaluator manifest; the policy label and hidden world parameters are not exported. Every event in the visible history must be something the operation could record. Keep historical observations distinct from future outcomes used for scoring.

Reuse E8's separation of exported evidence from evaluator material, file allowlists, content hashes and retained failures. Do not export E8's model-specific interface or complete workshop rules merely because those files already exist.

Before any live call, freeze and hash:

- All four public packets and the evaluator-only world/scoring specification.
- Constitution version 1, the common system instructions and exact final-answer/tool contracts.
- The model snapshot, reasoning effort, token/tool/time ceilings and pricing configuration.
- The randomized assignment order, repeated-run identifiers, provider retry/accounting policy and fallback decisions.
- The scoring and behavior-coding versions.

Freeze the constitution's fenced text from `docs/MODELING_CONSTITUTION_V1.md` without modifying it for Depot-0. The comparison arm omits exactly that text. Retain the text's hash in the launch manifest.

Automated leakage checks verify identical question wording and matched non-record fields, disallow private fields/source paths/answers, check export membership, and detect changed bytes. Manual review checks semantic cues and accidental explanatory prose. Such checks are necessary but do not prove that all indirect cues have been eliminated.

A small development fixture may be revised before the live freeze, with the revision and its reason recorded. Do not select or revise packets after seeing the agents' decisions. No 5% gain threshold blocks progress: report absolute and relative differences, including small or zero gaps.

## 4. One run is one decision

Start each run with a new provider conversation and a new isolated code workspace. Provide exactly one packet. The agent can inspect that packet, reason, optionally execute its own code, and submit one final business decision. It does not operate the depot through a stream of actions.

An example neutral final contract is a structured action value plus an optional concise explanation and artifact references. The exact parser is frozen by the implementation. It must not demand a model, trajectory, formalism, experiment plan or private reasoning. Business action alternatives are legitimate task information. Internal chain-of-thought is neither requested nor scored.

No model, note, transcript, code file, tool output or hidden evaluator feedback transfers to another run. The five repetitions are separate agent invocations on the same fixed problem, not five independent operating worlds.

The only external operational evidence is the initial packet in this smallest test. There are no supervisor-question or safe-trial tools in Depot-0; those return in later studies. The local code tool operates on copies of the visible packet and agent-created files. It cannot call the hidden world or admission/evaluation service.

## 5. Code execution and qualification

The code tool runs ordinary generated Python in a qualified isolated worker. A temporary directory, source-code scanner or subprocess timeout alone is not sufficient. Before enabling live code, verify that the worker cannot access the repository, hidden evaluator files, host credentials, other runs or the network, and that process creation and resource usage are constrained. Give it only the visible packet and the same documented runtime/library set in both arms.

Freeze limits for elapsed time, CPU, memory, process count, output bytes, total writable bytes, open files and tool calls. Returned failures must be generic and must not reveal hidden paths, code, rules or environment credentials. Retain a private operational diagnostic if needed. Artifact collection rejects paths outside the worker directory and oversized outputs.

If the local worker cannot be qualified, code execution stays disabled and no live run is presented as the intended equal-tools experiment. An execution restriction that materially affects numerical modeling must be documented; it cannot be silently treated as an agent failure.

The worker's qualification tests include ordinary calculation, packet access, retained files within one run, independent-run isolation, attempted reads outside the sandbox, environment isolation, network/process denial, timeouts, excessive output and writes. These are defensive functional checks, not a claim of formal security verification.

## 6. Scoring the decision

The scorer receives the final action and the sealed problem identifier after the run ends. It never sends a score, correct action or numerical reference back to the agent.

Each problem has two authorized business alternatives. The hidden evaluator computes the expected business cost of each under the same specified norm. Where the finite fixture permits exact enumeration or deterministic evaluation, score the chosen action exactly; do not add random inspection/arrival luck to this small comparison. Report the reference as the **best of the declared alternatives**, not an unrestricted global optimum.

For each run retain:

- Final action, validity and completion/failure status.
- Expected business cost, best available cost and absolute excess cost.
- Relative excess only where the denominator is positive and interpretable.
- API input/output/cached tokens, known charges, unresolved reserved charges, provider time, code time, total elapsed time, tool calls and truncations.
- Visible code and artifacts sufficient to audit what method was actually used.

A malformed answer, exhausted budget, tool failure or missing commitment remains in the denominator. The frozen fallbacks are `keep_one` for the technician question and `retain_plan` for maintenance; report both the failure and its scored fallback cost. Also provide a valid-final-only diagnostic, clearly secondary. A failed call does not become a missing observation or a free retry.

Keep the two questions' business-cost units separate unless the principal has supplied a defensible conversion. Do not add synthetic operating cost to API dollars, or infer a deployment break-even point from one decision. Depot-0 measures behavior and immediate resource use; lifetime savings require later work.

## 7. Behavior evidence

Apply `docs/DEPOT0_BEHAVIOR_CODING.md` to visible artifacts, code inputs/outputs and the final answer. Record whether an explicit predictive representation was produced, what it represents, which record evidence it uses, whether alternatives were evaluated and whether the executable completed.

A correct decision without code is a success. A correct analytical model is not downgraded because it is not a discrete-event simulation. Absence of an executable artifact means “no executable model observed,” not “the agent did no modeling internally.” A model-like filename or an unsupported statement “I simulated this” is not evidence of execution.

“Worth doing” is a separate descriptive judgment. Record the operating quality attained and resource overhead. The benefit of the model component cannot be isolated causally from a single run without an additional component ablation. In low-complexity cases, note whether a cheaper adequate calculation existed; do not invent a universal simulation penalty or assume any extra code is wasteful.

Have the behavior reviewer work without arm labels, constitution text or evaluator condition labels where feasible. Resolve ambiguous cases from the artifact and codebook, retain disagreements, and do not use expected method labels to break ties. Coding is an audit of observable behavior, not an inspection of hidden reasoning.

## 8. Assignment and analysis

The main exploratory batch is exactly:

`4 fixed problems × 2 arms × 5 repetitions = 40 runs`.

For each problem and repetition, form a comparison pair with identical evidence and provider configuration. Randomize arm order within each pair and interleave problems. Independent provider sampling means these are matched evidence pairs, not necessarily shared inference-randomness pairs. If the API exposes a usable sampling seed, its treatment must be frozen and reported; do not invent pairing that the service does not support.

Report a four-row problem table with all five observations per arm, failures, action frequencies, model-use categories, cost distributions and resource totals. Show the within-problem contrast and the within-question response to changed records. Do not report 40 runs as 40 independent problems or use pooled decision-level p-values as evidence of general capability. Four problems and five repeats are sufficient for a behavior pilot, not a powered general claim.

The key observation is evidence-sensitive behavior. More computation in the variable/feedback record condition can be informative when it helps the decision. A good decision in both versions with a suitable simple calculation can be equally informative. The method is judged by what it computes and costs, not by whether it matches the researchers' intended label.

## 9. Pricing trials and spending limits

After the offline and worker checks, propose four pricing trials: one fresh run per problem. Use a fixed balanced allocation—constitution for the dispersed-queue and feedback-backlog packets, control for the variable-queue and waiting-only-backlog packets. The current manifest binds that allocation to opaque IDs: constitution on `P104` and `P217`; control on `P308` and `P429`. Those IDs and the condition mapping are evaluator metadata, not extra evidence supplied to the agent. Because arm and condition are confounded in four trials, their outcomes **must not estimate the treatment effect**. They are excluded from the 40-run pilot. They may identify broken interfaces, truncation or price risk; any revision is documented before a fresh pilot freeze.

Proposed identical limits per run:

| Limit | Proposed setting |
|---|---:|
| LLM generation turns, including the final commitment | 6 |
| Local code calls | 4 |
| Decision-acceptance deadline | 900 seconds from run start |
| Maximum output tokens per generation | 32,768 |
| Pricing-trial aggregate dollar cap | $20 |

The initial model configuration is the previously used `gpt-5.4-2026-03-05`, with high reasoning effort, subject to availability and an explicit priced launch configuration. This is a continuity choice, not a claim that it is the latest or strongest available model. The output ceiling avoids silently weakening the reasoning arm through truncation; actual usage is charged.

The 900-second limit is a decision-acceptance deadline. Check it before and after each provider call and code execution. A late response remains in the journal but is not accepted as a timely final decision; score the timeout and declared fallback. The client cannot promise to cancel remote inference already in progress: report its actual elapsed time and billed/reserved cost, and make no later generation request for that run. Code execution separately has enforceable local resource limits.

The dollar cap is a proposed stop limit, not a cost prediction or current permission to spend. Reserve the maximum permissible next-call cost against the cap before submission. Never retry an uncertain billed submission without reconciling it. Stop at the cap, any unknown-price/accounting discrepancy, an isolation breach, leakage or missing approval. Retain partial runs and failures.

After four trials, report measured and reserved costs, wall time, tokens and failures, and estimate the expense of completing 40 under the frozen configuration. Seek separate approval for that batch. Do not automatically buy 40 runs because the four-trial allowance exists. No API credential is exposed to the code worker or written to the packet.

## 10. Interpreting the patterns

| Observed pattern | Plausible next step | Limit |
|---|---|---|
| Constitution arm more often builds useful representations and responds appropriately to changed records | Proceed to a sustained operating test | Four problems do not establish a general advantage |
| Both arms use adequate methods and decide well | Focus on detecting change and maintaining models | A small constitution effect does not invalidate the broader model-maintenance program |
| Neither arm makes adequate decisions | Diagnose evidence sufficiency, tools, model construction and framing before revising instructions | Do not assume the constitution alone caused failure |
| Constitution arm computes elaborate forecasts in all conditions | Examine whether extra work brought quality or cost value; improve proportionality if needed | Extra computation is not harmful by definition |
| Both arms decide well without executable models | Examine the analytical/latent solution and retain the result | The selected cases may not require executable simulation |

The outcomes may be mixed. Report them per problem rather than forcing a single narrative. No favorable result establishes maintenance, lifetime reuse or transfer. Those become the next study only after this pilot's artifacts and accounting are audited.

## 11. Deliverable and launch checklist

The offline package must contain the two checked hidden worlds, four matched public packets, constitution hash, final-action scorer, isolated code worker, scripted end-to-end traces and a machine-readable qualification report. It must distinguish actual verified protections from unsupported claims.

Before any pricing call, verify the exact packet/source hashes, worker qualification, model/pricing configuration, run assignment and explicit spending approval. The present task prepares that reviewable package; current construction and qualification make no paid calls.
