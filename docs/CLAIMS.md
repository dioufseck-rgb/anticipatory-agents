# Situated models: claims and evidence boundaries

25 December 2026. Execution baseline v1.1, derived from the principal's proposed
plan and its technical review. This is a research program, not a declaration that
its claims have been established. Implementation starts from
`ec104f2351c0b72bd95c65b3047135554d1258bf` on
`research/model-lifetime-l1-20261225`; work proceeds on
`architecture/situated-agent`.

## Central claim

An agent acting in a changing situation can decide better, at lower lifetime
cost, when it builds an explicit executable model of that situation and of
itself, uses the model to choose actions and decision times, checks predictions
against events, and revises the model when evidence warrants revision.

The claim is conditional on regime and can fail. Build once, use many times
means retaining an admitted mechanism across operations and paying for checking
and revision when required. It does not mean rebuilding at every decision or
assuming that a once-admitted mechanism remains adequate forever.

| Claim | Question | Primary evidence required |
|---|---|---|
| C1 Use | Does model-based assistance improve decisions or reduce computation at matched quality? | Same-information direct low/high, notes, tuned rule, model with LLM selection, model with computed selection; case-level paired loss, failures, time and API cost. |
| C2 Timing | Does a next decision time derived from the model improve operation? | Same model and action selector; report-driven, tuned periodic, simple deadline/slack timer and model-timed agents; explicit attention and delay costs. |
| C3 Self-model | Does representing the agent's delays, commitments and later behavior help? | Ablations of internal knowledge with the physical world and its constraints held fixed; distinct tests of delay knowledge, commitments and continuation behavior. |
| C4 Map | Can reports be reconciled into state accurately enough to preserve value? | Equal report streams; true-state reference, typed LLM mapper, prose/worksheet baseline; decision loss and provenance errors. |
| C5 Evaluate | Can prediction failures reveal a wrong model early enough? | No-change, parameter-change and structural-change streams; first revealing evidence, detection delay, false alarms and diagnosis. |
| C6 Maintain | Can parameter and structural repairs restore value without erasing commitments? | Frozen, parameter-only, structural, perfect-repair and simple-adaptation arms; supplied then live detection; maliciously or accidentally wrong patch challenges. |
| C7 Build | Can independently built models become adequate from accessible, possibly incomplete evidence? | Independent build lineages; public development, bounded private admission and sealed final evaluation; failures included. |
| C8 Lifetime | Does benefit repay construction, monitoring and repair? | Long streams, independently built artifacts, all costs and failures retained; operating loss, API dollars and elapsed time reported separately, with a predeclared economic or quality-constrained criterion. |

Predictive anticipation and endogenous timing are distinct. ED1 already queries
future consequences and reconsiders actions sequentially. Its event-driven,
free-notification, paused-deliberation harness does not isolate C2.

## What the current repository establishes

| Item | Supported statement | What it does not establish |
|---|---|---|
| ED1 | On 11 cases completed by all arms, mean summed action regret along sampled paths fell from 4.678 to 1.305 with fixed model experiments; mean full episode time fell from 206.1 to 110.6 seconds. | Exact expected whole-policy loss; a reliable realized operating-cost gain; high-effort comparison; construction or repair. The extra direct episode failed and stays in the assignment count. |
| ED1 experiment design | The LLM requested valid and targeted experiments, but adaptive design added little here at substantially greater API cost. | That live experiment design is economically valuable, or that the skill is unnecessary in other settings. |
| B1 and L1 builds | Four behaviorally admitted predictors from complete descriptions. B1 build 1 and the L1 build derive dynamics inside native DEVS transitions. | Four independent mechanistic DEVS syntheses: B1 builds 2 and 3 calculate schedules before DEVS execution and replay them. Their replay networks can be valid DEVS while supporting a different construction claim. |
| L1 reuse | One admitted dynamics core assisted 33 decisions over three fresh operations without rebuilding and matched 890 withheld transition checks. | General build reliability; maintenance of changing laws; API-dollar break-even. Supplied and built arms received unequal completed planning futures under a transition cap. |
| C2-WORKSHOP-0 | The native workshop advances during deliberation. On 12 development cases, full reporting and delay 0.5, both proactive timers lowered mean operating loss from 42.083 to 30.125 versus report-driven control. At delay 2 the model timer averaged 79.750 versus 80.167 for the simple timer: one case won, one lost, ten tied. | Broad superiority of model-derived timing; a learned self-model; optimal scheduling; an LLM benefit. All arms use a supplied action rule and known fixed delay. The exact timing headroom gate remains open. |
| Earlier timing battery | The program summary reports 96% of available gain versus 78% for a self-timed prose agent, with one pass criterion missed. | C2 in the current workshop. Link and independently verify the evidence archive before publication. |
| Announced-notice v0.5 result | The proposed plan reports 48/48 classifications and a small repair test. | Verified workshop evidence on this branch. Archive identification and verification remain pending; unrelated `docs/V05_*` files must not be used as its backing. |

Sources: [ED1 development report](../results/ed1/live/development-001/REPORT.md),
[B1 source qualification](../results/model_build_b1/live/B1_Pilot_Report.md),
[L1 development report](../results/l1/live-001/REPORT.md),
[workshop clock probe](../results/architecture/workshop-clock-001/REPORT.md).

## Experiments and pass criteria to freeze before paid runs

The table preserves E1–E9 from the proposed program. Numerical thresholds below
are proposed targets, not completed results. Every experiment needs a dated
protocol, actual sample-size justification and sealed evaluation assignments.

| Experiment | Claim | Comparison and decision |
|---|---|---|
| E1 Use | C1 | Compare direct low/high, notes, tuned rule, LLM selection over model evidence, and computed selection. Support is lower regret than strong alternatives, or matched quality and reliability at materially lower time/cost. If direct high is within 5% of optimum in a nondegenerate regime, state the regional efficiency claim and separately test six jobs. |
| E2 Error tolerance | C1; targets for C4–C7 | Offline duration/failure-law perturbations and mechanism omissions. Produce an adequacy region indexed by error type, state, action margin and regime, not one universal scalar tolerance. |
| E3 Timing | C2 | Equal model, selector and evidence; report-driven, tuned periodic, simple timer and model timer. Sweep attention cost, report coverage and delay; report winning, tied and losing regions. A qualification microcase precedes the workshop experiment. |
| E4 Self-model | C3 | No delay knowledge; known own delays; delays plus commitments; these plus observed continuation behavior. Keep actual plant constraints unchanged. Hold the scheduler fixed or use a declared crossed design. |
| E5 Map | C4 | True state, typed mapper and untyped report-reading baseline; clean, late, conflicting and withdrawn reports. Compare decision-relative adequacy with E2 regions. |
| E6 Evaluate | C5 | Statistical detector, LLM diagnosis and combined detector/diagnosis. Include expected events that fail to arrive. Fix false-alarm requirements before testing; measure from first revealing evidence rather than hidden change time alone. |
| E7 Maintain | C6 | Frozen, parameter-only, parameter-plus-structure, perfect repair, re-tuned rule and direct LLM. Supply detection first, then make it live. Test bad patches and migration invariants. |
| E8 Build | C7 | Complete, incomplete-plus-logs and faulty-plus-logs specifications. Independent builds are the unit; failed builds remain failures. Majority admission within bounded revisions is a proposed target, separate from final adequacy on untouched evaluation. |
| E9 Lifetime | C8 | Full agent, capability ablations, direct high, notes and re-tuned rule over quiet and changing periods. Charge construction once, reuse repeatedly, charge every attempted repair and failed operation. Repeat main arms in a second domain once its implementation and evidence are available. |

## Evidence and accounting rules

1. Keep model mechanism, norm, experiment design, continuation policy and action
   selection separately identifiable. A rollout under a fixed rule is not an
   optimal-continuation value and not a learned model of the LLM's own choices.
2. A query must identify model version, state snapshot, conditional scenarios,
   horizon, continuation, norm and completed futures. Primary paired comparisons
   use the same completed exogenous futures; truncated paths have no terminal
   cost and cannot silently enter a mean as if complete.
3. Admission feedback is information for adaptation. Keep final evaluation sealed
   from builders, selectors, admission feedback and prompt tuning.
4. Reference optima obey the same available information, outcome-revelation
   times, legal actions and physical delays. A perfect-information solution is a
   bound, not an attainable controller ceiling.
5. Do not divide by a zero or near-zero optimum. Declare absolute-loss criteria
   for those regimes and report them even when no paid run is warranted.
6. Lower operating loss with API cost merely listed beside it does not prove
   lower lifetime economic cost. Use a predeclared conversion authorized by the
   principal, or a quality/reliability-constrained expenditure comparison. Never
   add seconds, dollars and weighted tardiness without a declared conversion.
7. Case-level or stream-level pairing does not make repeated LLM calls
   independent experimental units. Build reliability requires independent
   lineages. Pilot precision extrapolation is not a power calculation.

## Current implementation boundary

Phase A introduces supplied contracts, adapters, a computed selector and a native
clock qualification harness. The subsequent workshop integration runs the world
during deliberation, supplies clean typed reports and stops projections at unseen
inspection outcomes. All 1,456 retained assignments passed independent physical,
information-timing and norm audits. It does not make the mapper, evaluator, builder or
maintainer live. Schema metadata can grow at the interface level; executable
structural migration is not implemented merely by declaring that interface.

See [the execution roadmap](SITUATED_RESEARCH_PLAN.md),
[DEVS specification](AGENT_DEVS_SPEC.md) and
[C2 qualification protocol](C2_CLOCK_PROTOCOL.md).
