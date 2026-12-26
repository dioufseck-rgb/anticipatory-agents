# Depot-1: coupled quarterly planning

**Offline development protocol and proposed studies. No paid execution is authorized by this document.** This replaces neither the Depot-0 record nor its failed assignments. All Depot-1 development packets, baseline searches and proposed probe results are development evidence, excluded from a later main comparison.

## 1. Question and scope

Depot-0 showed that direct high-effort reasoning could produce correct quantitative decisions in the small binary tasks. Two of four pricing assignments failed the response contract, and no code request was accepted. Depot-1 therefore increases the decision horizon and action space while repairing the interface. It does not assume that executable simulation must win.

The manager chooses technician capacity and maintenance deferral for each of four quarters. Stochastic arrivals and service times compete for shared technician capacity; delayed maintenance can create later corrective work. Capacity, queues, maintenance backlog and later workload therefore interact. The principal supplies the business objective and authority. The agent's task never names a modeling method.

The immediate question is whether high-effort reasoning already answers these development cases adequately, and what it costs. The proposed main comparison asks whether executable tools improve the decision and whether the unchanged modeling constitution adds value. Continuing operation, model repair and transfer remain later questions. One synthetic depot cannot establish the broad claim that an agent can enter arbitrary unfamiliar operations.

## 2. Decision, evidence and hidden world

One accepted decision is a four-quarter plan:

```json
{"quarters": [
  {"technician_hours": 48, "deferral_fraction": 0.5},
  {"technician_hours": 48, "deferral_fraction": 0.5},
  {"technician_hours": 48, "deferral_fraction": 0.5},
  {"technician_hours": 48, "deferral_fraction": 0.5}
]}
```

The current development authority permits technician hours in `{36, 48, 60}` and deferral fractions in `{0, 0.5, 1}` per quarter: 9 quarterly choices and 6,561 complete plans. These are business actions, not prescribed methods. The displayed plan is the current-plan fallback, not a recommended answer. Final source, packet and manifest hashes bind the exact units, objective weights and opening state.

Public evidence contains the manager's question, procedures, resource constraints, costs and targets, opening maintenance register, current plan, and ordinary historical operating records. Procedures explain what an operator could know about work priority and deferral. Records expose arrivals, work done and the operational consequences needed to estimate the relevant relationships. The code workspace receives the direct packet object at `/work/packet.json`; there is no implicit `packet` wrapper.

The hidden evaluator owns generation rules, latent parameters, future random streams, reference search and scoring. None is accessible from agent tools. Historical records and held-out future evaluation scenarios use separate seeds. Packets must not disclose setting labels, future realizations, favorable actions, reference costs or names such as `feedback_rate` or `requires_simulation`. Keep ordinary non-record instructions constant across settings where their business facts allow it; disclose and justify any actual difference rather than claiming a matched pair that is not one.

Use three development settings, with opaque public packet IDs `D101`, `D207` and `D319`: privately, easy/slack, variable load and strong feedback. Each quarter contains twelve five-hour weekly operating windows. The 36/48/60-hour choices staff the first three/four/five hours of every window. Ordinary repair counts are Poisson; arrival times can be dispersed or concentrated in a weekly window, and service work is lognormal. Delayed maintenance raises the next quarter's per-fleet-unit Bernoulli corrective-work hazard. Each quarter's nondeferred maintenance is booked in twelve equal, nonpreemptible weekly blocks after existing repair backlog, competing with newly arriving repairs. The reference is an explicit continuous-time event/calendar calculation, not a DEVS implementation. These mechanisms are evaluator documentation; public records expose ordinary operating facts, not these latent parameter labels.

The exact parameters, record schema, seeds and numerical results are fixed in the offline report and machine-readable manifest. These are deliberately constructed synthetic cases, not representative samples of real depots.

## 3. Offline comparison and qualification

Before any paid run, compare every setting using the same business objective and independent future evaluation draws:

| Comparator | Information and role |
| --- | --- |
| Full-information best-found plan | Hidden-world information; disclosed search coverage and computation. A privileged-information reference, not an agent-achievable answer or a claim of an unrestricted optimum. |
| Evidence-based best-found plan | Public packet only; its fitted assumptions, candidate search and compute are recorded. Independent held-out evaluation prevents choosing and scoring on the same random draws. |
| Current plan | The operational default and failure fallback. |
| Simple fixed policies | A preregistered small set of fixed staffing/deferral rules. Report each, including ties. |
| Averages-only policy | Estimate mean offered work and capacity from the packet; suppress within-period variation and use the frozen average-based choice rule. |
| Myopic policy | Optimize a quarter using the frozen available information and immediate objective; document what state it carries and which future consequences it omits. |

The offline comparison enumerates all 6,561 feasible plans using 64 tuning scenarios and evaluates selected policies on 1,024 independent scoring scenarios. The packet-only estimator fits arrival rates, durations and deferred-work consequences from historical records without a hidden configuration argument. Comparators include the current fixed plan, a reserve rule, a mean-only optimizer, quarter-lookahead and a fitted search over the nine plans that repeat the same action in every quarter. Their precise definitions and source version accompany the results. Describe search results as best on that grid under the stated estimator and sampled objective. Finite Monte Carlo search does not prove the minimum of the exact stochastic expectation. Record seeds, tie-breaking, uncertainty and evaluation cost. Common future streams provide paired policy differences; where finite-sample ties or close rankings remain, report them.

There is no universal percentage or minimum-effect progression threshold. A useful offline result identifies where a simple answer suffices, where fuller foresight changes the decision, how large and uncertain the difference is, and whether public evidence supports that foresight. A baseline tie is a finding. If the evidence-based reference cannot recover the benefit available to the full-information reference, distinguish evidence insufficiency or estimation error from an agent's prospective failure. Do not strengthen a setting after seeing its LLM results to manufacture a favorable comparison.

**Observed limitation:** all three full-information and packet-only selections repeat one action every quarter: 36 hours with no deferral in `D101`, and 60 hours with no deferral in `D207` and `D319`. Searching the nine fitted constant plans selects the same plans as the 6,561-plan search. The enlarged action space therefore has not established a need for a variable four-quarter plan or a difficult problem for direct LLM reasoning. The constant-plan selector still uses a fitted stochastic model to compare its nine choices; this tie does not show that selecting a good fixed policy is free or that modeling has no value. The priced reasoning-only probe tests whether the LLM already finds those policies adequately.

| Development packet | Selected plan cost | Current-plan excess | Averages-only excess |
| --- | ---: | ---: | ---: |
| `D101` | $11,652 | $4,389 | $0 |
| `D207` | $25,477 | $7,315 | $5,684 |
| `D319` | $20,858 | $13,420 | $8,607 |

These rounded costs are synthetic annual operating dollars on common held-out futures, not agent results. The easy setting also ties the simple reserve rule. In the other two settings that rule costs about $2,067 and $3,523 more than the selected plan. For scale, one quarterly staffing increment purchases twelve technician-hours for $780; waiting costs $30 per operating-window hour and terminal maintenance costs $110 per unfinished hour. The [offline report](../results/depot1/offline-001/REPORT.md) retains all comparators, physical outcomes and paired Monte Carlo intervals. Those intervals condition on fitted models and selected plans: they do not propagate six-programme estimation uncertainty or establish expected-cost optimality. The engineered packet-only fit knows the functional family, and completed-only service durations can underrepresent long unfinished jobs. These limitations remain even when it selects the same plan as full information.

Qualification covers plan validity and all authorized action boundaries; deterministic seed replay; stochastic workload and coupled capacity/backlog behavior; independently checked transitions and objective accounting; public-packet leakage; scorer isolation; and complete native tool request → execution → observation → commitment traces. The event/calendar reference with quarterly maintenance stocks is checked against an independent scalar implementation; neither is described as a PythonPDEVS model. Scripted or fake-provider traces establish plumbing, not LLM behavior. The offline report must distinguish checks actually run from intended checks.

## 4. Reasoning-only development probe and pricing stop

Propose **3 development settings × 5 fresh invocations = 15 decisions**, all using the same model snapshot as the later comparison and `high` reasoning. Each invocation starts a new conversation, sees one packet and has no code tool or constitution. These are 15 invocations on **three fixed evidence cases**, not 15 independent operating cases. Retain all assignments and failures.

First run one invocation per setting in a frozen randomized order. Stop after those three and report actual token usage, cost, elapsed time, valid-decision rate, truncation and interface failures. The remaining 12 invocations require a separate go-ahead based on that report; the first three stay in the 15-run development set. No main-study launch follows automatically.

Proposed caps are **$5 per decision, $15 for the first three and $75 inclusive for all 15**. The remaining stage has at most $60 available and cannot reuse an overrun from the pricing stage. These are conservative spending ceilings, not predicted expenditure. The proposed configuration is `gpt-5.4-2026-03-05`, `high` reasoning, up to 32,768 output tokens per generation and six generations per decision. The [official GPT-5.4 model page](https://developers.openai.com/api/docs/models/gpt-5.4), checked during this preparation, lists $2.50 per million uncached input tokens, $0.25 cached input and $15 output. The ledger must use the frozen applicable rates, reject contexts beyond 272,000 input tokens under this standard-price configuration, and reserve maximum next-call exposure. Availability and the exact launch configuration still require verification at launch; this is not a claim that the snapshot is the newest available model.

For scale, one uncached call with 10,000 input and 5,000 output tokens costs $0.10 at those rates; 30,000 input and 15,000 output tokens costs $0.30. Fifteen single-call decisions at those illustrative usages would cost $1.50–$4.50. This is an example range, not a reliable forecast; schema retries and multi-call work add charges. Depot-0 observed $0.20219 across four short single-generation trials (about $0.05055 each), but none completed a tool loop, so extrapolating that average to code-using decisions is unsupported. The first three Depot-1 calls are the measured pricing check. The launch manifest is authoritative if a reviewed configuration supersedes this draft.

A development probe may reveal a broken contract, truncation or an insufficiently discriminating case. Any repair creates a documented version; do not silently replace failed assignments, combine incompatible versions, or count redesigned cases as confirmation. No credential is requested, read or used during the current offline task.

## 5. Proposed main comparison

Every fresh main packet appears in each arm:

| Arm | Model and evidence | Available means |
| --- | --- | --- |
| 1. Reasoning only | Same snapshot, high reasoning, packet and business authority | Native final commitment; no code tool; no constitution |
| 2. Code | Same as arm 1 | Native Python tool and final commitment; no constitution |
| 3. Code plus constitution | Same as arm 2 | Append exactly the frozen version-1 modeling constitution |

The proposed smallest main design is **5 fresh independently generated evidence cases per setting × 3 settings × 3 arms × 1 invocation = 45 decisions**. This is 15 paired operating cases, not 45 independent worlds. Proposed cap: **$225 at $5 per decision**. Sample size and budget remain proposals to be reconsidered after development, justified for the descriptive precision sought, then frozen before any main call. Forty-five decisions do not guarantee a conclusive result. Main evidence histories and future scoring streams must be fresh and excluded from development tuning; the generator and settings are frozen before drawing them.

The model snapshot, reasoning effort, maximum output per call, total generations, elapsed deadline and total dollar allowance are equal across arms. Tool computation counts against the same elapsed decision allowance; a code arm receives no extra LLM calls to offset tool exchanges. Report actual use as well as ceilings. Randomize arm order within cases, balance execution order where feasible, and preserve the frozen assignment list. Do not transfer artifacts or conversations between assignments.

Arm 2 minus arm 1 estimates the effect of **access to executable tools under these budgets**. It is not automatically the effect of modeling: reasoning-only agents may make explicit analytical forecasts, and code may only summarize records. Arm 3 minus arm 2 isolates the appended constitution within the shared code interface. Do not infer a modeling mechanism merely from the arm label or a correct choice.

## 6. Native interface, failures and accounting

Use native function calls, preserving output-item boundaries, call IDs, arguments and execution receipts. `execute_python` accepts source text; `submit_plan` accepts the four-quarter plan and a brief public business basis/consequence summary. The final contract must not request hidden reasoning, a prescribed formalism or an initial provisional plan. Unknown or unsupported behavioral claims remain unknown. A final explanation alone cannot establish when a forecast was formed.

The present interface qualification is offline. Actual provider behavior remains unqualified until an approved live stage. The reasoning-only pricing probe can exercise native final submission, but cannot demonstrate a live Python request → observation → final exchange because it has no code tool. Report that limitation after the probe; a later code-enabled launch needs its own explicitly approved live check rather than treating mocked success as observed provider/tool behavior.

Proposed shared ceilings are six provider generations, 32,768 output tokens per generation, four Python attempts where available and 900 seconds to accepted commitment. A malformed final call allows at most **one schema-only retry**, within the existing generation/time/dollar limits, with the next call forced to `submit_plan`. The retry cannot give a business hint, a score or another code opportunity. Invalid arguments, code errors and timeouts consume their applicable attempt allowance. Multiple returned calls are handled deterministically, in order; no code runs after a valid commitment. Uncertain billed submissions are not blindly retried.

Code execution reuses the qualified isolated worker: visible packet and bounded per-run text artifacts only; no repository, hidden evaluator, credentials, other assignments or network access. Its current per-call bounds are 3 CPU seconds, 6 wall seconds and 256 MiB address space. Document actual library availability and output/file limits. A missing or failed isolation preflight stops the batch. No fallback to host execution is permitted. Raw provider reasoning content is neither requested for scoring nor exposed; store a neutral placeholder where needed while retaining public messages and tool events.

Malformed or missing decisions, exhausted budgets, late responses and tool/provider failures remain in the denominator. Use the frozen **current plan** for operational fallback scoring, recording `fallback_used` separately from valid final commitment. A good fallback never becomes a successful agent decision. Archive late outputs and unresolved cost reservations without accepting them as timely plans. Report valid-only results only as a secondary diagnostic.

Reserve the priced maximum next-call exposure before submission. Stop for unknown pricing, insufficient remaining allocation, unresolved submission accounting, changed frozen inputs, leakage, isolation failure or missing approval. Record actual and reserved costs separately; do not count a reconciled reservation twice. No failed or unstarted assignment receives an undocumented free replacement.

## 7. Measures, artifact coding and uncertainty

For each assignment retain the final plan, validity/status, fallback, expected or Monte Carlo business cost, benchmark definition, absolute cost difference, and relative difference only with an interpretable positive denominator. A sampled best-found reference can lose on independent evaluation; retain negative differences rather than clamping them to zero or claiming an exact regret bound. Keep synthetic business units separate from API dollars. Record input/cached/output tokens, usage-derived charges, unresolved reservations, generations, code attempts, provider time, code time and wall time. Include failures in quality and cost summaries.

Code observable evidence for four distinct questions:

- **Foresee:** which future consequences or counterfactuals appear in public predictions, artifacts or final business explanations? Mark whether a timestamped artifact predates commitment; do not treat final prose as proof of prior forecasting.
- **Build:** did the agent create an explicit predictive representation, and what records or stated assumptions support it? Prose recurrence, analytical forecasts and executable models are distinguishable categories.
- **Run:** is there a successful execution receipt, failed execution, drafted-only source, or no observed execution? Numerical claims alone do not prove execution.
- **Change the decision:** do observable candidate plans and later artifacts show a change? Otherwise record **unknown**. Do not require an initial plan merely to make this field measurable; that would add a behavioral intervention to the main task.

Use the Depot-0 artifact-based codebook with Depot-1-specific examples. Blind initial coding to arm and hidden setting where feasible, then reveal scores for error analysis. Report unsupported precision, sensitivities, evidence estimates and assumptions descriptively. Do not equate longer code, a named formalism, simulation everywhere or an intended label match with success. No output field asks for private chain of thought.

Publish all case-level results and paired arm differences. For the main design, aggregate within independently generated cases; if repeats are later added, average or model them within case before uncertainty calculations. Repeated invocations of a single packet estimate agent variability conditional on that packet, not independent operation-level replication. Use paired case summaries and descriptive uncertainty, stratified by setting. Report stochastic evaluator uncertainty separately from between-case and agent variability. Avoid asymptotic significance claims based on the probe's three cases or a false sample size of 15. The main study is a small synthetic comparison, not a population-wide guarantee.

## 8. Continuing-operation study: design only

Do not launch this extension as part of the probe or main comparison. Proposed episodes release new quarterly records, retain the principal's immutable objective and authority, and allow future-quarter replanning without rewriting executed actions or outstanding commitments. Log each committed version, realized action and liability. A later change must preserve commitments already incurred or obey the same explicit cancellation terms in every arm.

Proposed strategies are:

| Strategy | Persistent state and permitted adaptation |
| --- | --- |
| Revise persistent model | Retain code, fitted state and notes; revise them within the common budget as evidence changes. |
| Rebuild | Receive the same accumulated raw records and commitment ledger; build fresh executable artifacts each decision, with previous generated models/notes withheld. |
| Notes only | Retain bounded public notes and raw records; reason without executable model tools. This is a bundled memory/tool comparator, not a pure model-maintenance contrast. |
| Frozen model | Retain and execute the initial admitted model under its frozen structure and fitted parameters, with the same bounded note allowance as the persistent-model arm. Permit only documented input/state updates through its original interface; prohibit executable parameter refitting or structural repair. |

All arms receive the same raw-observation fields, objective, authority, deadlines and total episode budget, including initial construction and admission. State/artifact size limits are frozen. Assign before initial build; use a fixed functional admission test with no hidden reward or optimal-action feedback, the same attempt limits and the same initial evidence. Keep initial admission failures in intention-to-treat results, even if the agent can still submit a valid business decision or later recover within its assigned strategy and budget. A missing or invalid business commitment uses the declared current-plan fallback. A successful-model-only comparison is secondary and cannot erase or causally generalize past admission failures. The frozen-model arm cannot be granted an oracle model or selected from the best successful persistent run; without an admitted initial model its initial failure remains recorded.

“Frozen” constrains the executable artifact, not private cognition: that agent may still respond to new records in its business decision. Code any new public analytical forecasts separately. Persistent versus frozen therefore tests permission to maintain the executable model under these rules, not whether all possible internal modeling can be stopped.

The hidden episode contains an unannounced, predeclared rule or parameter shift, plus matched no-shift episodes. Goals and costs do not drift. Do not announce the change through a schema change or condition label. Offline qualification must show that post-change ordinary records can identify the relevant consequence sufficiently to support adaptation; quantify ambiguity caused by stochastic noise and limited exposure. A method should not be penalized for failing to infer an observationally indistinguishable mechanism. Include cases where the frozen model remains adequate.

Freeze shift time, magnitude, mechanisms, observation opportunities and scoring before paid episodes. Use paired exogenous streams keyed independently of policy-dependent simulator call order; resulting action-dependent observations may legitimately differ. Measure detection evidence, forecast error, revision cost, decision quality, recovery time and total lifetime resources. Observed artifact changes and precommitted forecasts support maintenance claims; retrospective self-reports alone do not. Repeat decisions within an episode are not independent units: pair and summarize by episode. Specify new sample size, budgets and admission rules in a separate approval package.

## 9. Freeze and short approval list

The implementation's offline report records actual results, limitations and commands; this protocol does not convert proposed checks into completed ones. Before any pricing call, freeze public packets, private world/scoring specification, baseline algorithms, future seeds, model snapshot, unchanged constitution text, prompts/native schemas, retry and fallback rules, worker profile, source hashes, assignments, cost rates and reservation policy. Record all development revisions, including baseline ties and cases on which direct reasoning is adequate.

The next approval request must identify only the concrete decisions still required:

1. The exact three-run reasoning-only pricing manifest, model/output configuration and **$15 cap**, with **$5 per decision**.
2. After its report, the unchanged remaining 12 development assignments and **$60 additional cap**; any revised version requires its own freeze.
3. Separately, the proposed fresh main design, final sample size and budget; the present 45-decision/$225 design is not authorized.

The continuing-operation extension requires a later protocol and approval. No credential handling, paid call, replacement run or main/continuing launch is authorized by offline construction or by this document.
