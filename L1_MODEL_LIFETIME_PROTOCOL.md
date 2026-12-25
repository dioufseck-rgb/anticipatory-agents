# L1 — Build once, use many times

25 December 2026. Initial protocol draft. A subsequent one-build/three-operation live development pilot was authorized by “Run it” and completed under a USD 10 ceiling; see [the execution report](results/l1/live-001/REPORT.md) for its narrower scope, results and amendments. The broader confirmation and maintenance program below remains proposed.

## Research question

Can an LLM invest once in a correct executable model of a mechanism, then use it across a sequence of operations to improve decisions at lower cumulative cost or latency than repeatedly reasoning directly? When the mechanism changes, can targeted maintenance preserve that advantage?

The object reused is **executable transition logic**, with its assumptions and admission evidence. Job parameters, current state, observations, and experiment results change. A simulation instance is recreated from each current snapshot; this is not rebuilding the model. A new operating day resets plant state but retains mechanism code and factual learning. It does not retain a simulated future as actual history.

ED1 established only development evidence about using a supplied model. It did not establish model construction, maintenance, or amortization. Its adaptive experiment design added substantial expense and usually reproduced the fixed experiment. L1 therefore holds the experiment policy fixed initially. Choosing better experiments remains a separate research question.

## Stages and comparisons

### L1a: stable reuse

Use the existing five-job workshop distribution and native PythonPDEVS interface. The environment mechanism remains fixed across each operation stream; fresh job parameters and hidden inspection outcomes arrive each operation.

| Arm | Mechanism access | Across-operation memory |
|---|---|---|
| D | Direct LLM decisions; no simulator | Persistent factual worksheet |
| S | Supplied admitted model, fixed experiments, LLM selection | Same worksheet allowance |
| B | LLM-built admitted model, same experiments and selector | Same worksheet allowance plus the explicit model artifact |
| R | Previously tuned rule, frozen before evaluation | Its declared parameters |

S separates the benefit of use from difficulty of construction. R remains a reference beside all LLM results. The exact solver is private evaluation infrastructure; its action values, future realizations, and hidden cases must never enter agent prompts or tools.

Build once **per independent lineage**, not per operation. Build from the public mechanism description and public development checks. Allow a bounded, predeclared number of failed construction/revision attempts before admission. Retain the spend, time, and outcomes of every attempt, including lineages with no admitted model. Once admitted, freeze source, assumptions, model interface, continuation policy, norm, experiment settings, prompts, and library versions before evaluation. No test-stream feedback to the builder during L1a.

A practical *development proposal*, not a confirmatory sample-size claim: three independent builds, each reused over 20 operations, paired with the other arms on the same case/outcome stream. This explores whether construction is repeatable and whether costs stabilize. Choose confirmatory lineage counts from development variability and a declared precision target. More operations under one build do not substitute for independent builds.

Use equal persistent worksheet capacity for D, S, and B, including at operation boundaries. The direct arm may consolidate factual observations; it is not deliberately made amnesic. If it synthesizes executable reusable code, that belongs to an additional build arm, not the direct-reasoning comparison. Keep the initial model/reasoning setting fixed across decision arms; a strong direct-reasoning setting must be evaluated before a broad intelligence/efficiency claim.

Use ED1's fixed experiment allocation as an initial development default: 512 transition credits per decision, up to eight paired replications per legal root, completion horizon, and fixed_rule_v1 continuation. These are supplied scaffolding. This tests reuse conditional on that scaffolding, not independent discovery of experiment design or a learned model of the LLM's own future behavior. Retain truncated paths and never label their partial costs terminal values.

### L1b: maintenance, after stable reuse works

Fork each admitted artifact into **frozen**, **parameter-update-only**, and **structurally revising** arms. Start the forks from the same source and active snapshot. Include direct LLM and tuned-rule comparators with the same observable reports. The maintainer must not receive the scenario label or hidden change time.

Run distinct stable/no-change, parameter-shift, and prerequisite-change streams. For example, a duration law changes, or completion requires a newly introduced clearance. An observation must make the discrepancy discoverable; the hidden world change alone is not an immediate observable signal. Parameter revision and structural revision are separate interventions.

Specify the physical change law first: whether an underway operation keeps its original deadline, is extended, or is held at a boundary. Do not make an apparent repair succeed by resetting active work. Each patch must preserve past events, current clock, resource ownership, completed work, and existing obligations unless the observed world rule explicitly changes them.

Require positive, negative, and preservation checks before activating a version. A rejected patch leaves the prior version and its accounting intact. Record detection delay from the first discriminating observation as well as from hidden change onset; count false alarms on stable streams. Failed repairs, missed deadlines, and fallback actions stay in the results.

**L1b is not implemented by the stable-state adapter.** Its allowed phases, action generator, readiness rules, snapshot schema, and continuation policy currently describe B2. A new prerequisite needs a coordinated versioned interface and migration contract; swapping one Python class is insufficient.

## Admission and DEVS qualification

A standalone artifact must expose `Workshop(AtomicDEVS)` with the B2 constructor and state contract. The native simulator executes its transitions. Constructors may initialize and copy state; they must not calculate a complete schedule and use DEVS only to replay it. A source review attests that actions and completions derive within transition logic. The review is bound to the source hash and retained separately from behavioral test results.

Behavioral admission checks setup, shared technician exclusion, machine retention, release times, mid-processing continuation, simultaneous completions, inspection failure/rework, successful release, and inspection prerequisites. Negative checks must reject forbidden actions without mutating inputs. Held-out diagnostics are evaluator-only and cannot be reused as builder feedback in the frozen trial. Passing public checks and a source-review attestation is not a proof of universal model adequacy or formal DEVS correctness.

For publication, record the DEVS specification: state space, time advance, internal/external/confluent transition conventions, input/output sets, and simultaneous-event handling. The current workshop is an autonomous atomic model with a pending intervention initialized at a snapshot; it is not a coupled port-network model. Qualify the specification, implementation, and observed traces together.

Generated Python runs only after explicit trusted-code review in this implementation. Native mode has user-level permissions and is not a code sandbox. Docker is not required.

## Measures and inference

Primary scientific outcomes are decision quality over the lifetime and reliability of build/admission. Dollars and wall seconds are separate economic outcomes; do not mix dollars with weighted tardiness using an arbitrary exchange rate.

Record construction, all failed attempts, admission, model loading, LLM selection, model queries, monitoring, patching, revalidation, and failure/fallback costs. Known API usage and unresolved reservations remain separate. Provider pricing must be frozen and checked when a paid experiment is proposed.

For N operations:

`total model cost(N) = build + admission + sum(use costs through N) + sum(repair and revalidation costs through N)`

Compare it with the direct arm's cumulative decision and memory costs on the same prefix. Report N = 1, 5, 10, 20 and the full observed curve; longer runs require a separate approved scope. Report startup cost and marginal operating cost separately. Never silently treat a supplied reference model as free LLM construction.

Under constant marginal costs, `N > startup_cost / (direct_cost_per_operation - model_cost_per_operation)` is a prospective dollar break-even estimate only when the denominator is positive. Actual cumulative crossings can reverse after repairs. Report first crossing and crossing sustained through the observed endpoint, including “not reached”; no claim about indefinite future savings. Unresolved usage makes cost crossings indeterminate.

A dollar/time crossing is a research success only with an independently specified acceptable quality margin and failure rate. Freeze those margins and primary endpoint before confirmation; they are open in this draft. Do not call the development scope conclusive. Pair by stream and summarize at independent model-lineage level, with cases nested inside lineage. Include failed builds in a build-success endpoint and intended-assignment accounting; report completed-only quality separately, never hide failures by dropping them.

Report realized operational loss across paired streams. Exact post-run one-step action regret can diagnose decisions, but the sum along one realized path is not the exact expected loss of the whole LLM policy. The current development clock pauses during deliberation; report wall latency honestly. A later deadline-aware arm must charge operational delay explicitly before claiming net benefit in real-time control.

## Implemented in this commit

- Inject an artifact-backed native execution function into ED1 experiments without changing the default supplied-model path.
- Bind an admitted source hash to every query's model version; reject changed artifact files, including queries on an existing session.
- Load one model class for reuse across decision sessions and operations; clone plant state for each rollout.
- Retain source-review and public behavioral admission records, including rejection records.
- Carry the agent's factual worksheet across operation boundaries through an explicit runner argument.
- Keep build/validation/use/repair accounting and unresolved usage separate, with cumulative dollar crossing diagnostics.
- Run an offline supplied-model/scripted-controller integration check. No API client or live mode exists in the L1 demo.

## Initial implementation checklist (status after the first pilot)

1. Completed for the development pilot: connect the bounded builder to the L1 class contract and record provider receipts for every build/repair attempt. The existing B2 builder produces a `predict` interface and is not automatically compatible.
2. Freeze independent lineage/stream assignments, hidden diagnostics, memory parity, failure/fallback handling, prompts, maximum attempts, and the primary comparison.
3. Completed for the development pilot: add a paired live L1 runner with resume-safe assignment and lifetime spend ceilings, using the existing journaled OpenAI provider. The live entry point is now `studies.model_lifetime_l1.pilot`; the offline demo remains separate.
4. The subsequent “Run it” authorized this small L1 pilot, which used USD 2.1848 under a conservative USD 10 ceiling. It did not authorize the larger confirmatory scope. The earlier ED1 authorization remains separate.
5. Run stable reuse first. Implement and qualify structural migration separately before L1b.

## Reproduce the offline check

From the repository root, on Windows or Linux:

```text
python -m pip install -r studies/experiment_design_ed1/requirements-live.txt pytest
python -m pytest -q tests/model_lifetime_l1 tests/experiment_design_ed1 tests/workshop_b2
python -m studies.model_lifetime_l1.demo --out runs/l1/offline-001 --operations 3
```

The SDK is installed only because the existing B2 mocked-builder regression tests inspect its package version. No network API request is made. Use a virtual environment so isolated native workers can resolve PythonPDEVS.

Choose a fresh output directory for every check. This prevents overwriting prior evidence. No key is needed.
