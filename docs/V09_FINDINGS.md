# V0.9 consolidation findings

## Outcome

The three existing tasks now operate through a common configured runtime and
shared agent kernel. Energy, navigation, and contact are registered domain
profiles. All three domain decision functions call the same transaction
implementation and use shared model, evidence, budget, plan, memory, and
self-reference mechanisms.

The architecture preserves the experimental distinction between acquiring
evidence, adopting a model, installing a plan, and executing a commitment.
Domain physics and planners retain their original implementations.

## Exact historical equivalence

The independent validator reproduces all **18 recorded sessions**:

| Domain | Historical sessions |
|---|---:|
| Energy/facility | 6 |
| Navigation | 8 |
| Contact | 4 |

Across **376 accepted decisions and one rejection**, **4,650 exact comparisons**
match. Original public requests and packet IDs, complete successor states,
results, and final saved artifacts are preserved. The validator loads frozen
V0.8 separately and checks the original raw responses without rebinding IDs,
removing fields, or applying numerical tolerances.

This is evidence of behavior preservation for the recorded trajectories. It
does not establish equivalence for every possible policy or constitute a new
LLM experiment. The new generic bridge has a separate protocol and tests.

## Validation

The complete suite passes **487 tests, zero failures, zero errors, zero skips**.
This includes the existing 454 tests and 33 new tests for the kernel,
configuration/runtime, bridge, and common conformance requirements.

The new tests cover atomic failure at preparation/action/finalization, evidence
without automatic adoption, adoption without automatic replanning, preservation
of accepted commands, prospective records before physical execution, and
independence from hidden state. They also cover malformed JSON, stale decisions,
configuration consistency, actual external-controller invocation, and replay
tampering/checkpoint consistency.

An independent fourth counter-domain fixture registers and executes through
the shared kernel and runtime without editing their implementation. This tests
the extension contract; it is not a fourth research benchmark.

## One controller in three configurations

The same ordinary periodic-replanning callable completes one clean episode per
profile, reading action fields from the public organization descriptor:

| Profile | Outcome |
|---|---|
| Energy | 24 hours completed, no missed jobs, no unserved background demand; residual work is within the solver tolerance |
| Navigation | Goal reached in 10 ticks |
| Contact | Goal reached in 6,080 ms, all 12 contacts at the prepared time |

The demonstration has 11, 5, and 5 accepted decisions respectively. It performs
no diagnosis, model revision, or LLM inference. Its purpose is to demonstrate
one callable controller operating the configured lifecycle, not to compare
adaptive performance. Full results are under `results-v0.9/`.

## Self-representation

The common organization view derives agent identity, owned model history,
active versions, plan dependencies, component roles, operation fields/effects,
clock units, and budgets from the registered implementation and owned records.
It can therefore describe the same relation in all domains: a currently active
model can differ from the version used to compile the installed plan.

This remains structural reflection. Predicting the consequences of the agent's
own modeling operations is a future empirical capability, not an outcome of
this refactor.

## Scope

Configuration selects registered domain implementations and supplies private
scenario inputs and agent budgets. It does not replace domain code with a
universal physics language. The grid planners and facility optimizer remain
separate to preserve their numerical identities and prepared commands.

New model construction, learned transfer across worlds, real-time computation
cost, a predictive model of the modeler, and Rosenian organizational closure
remain separate research questions. V0.9 provides one concrete core on which
those questions can now be tested across multiple domains.
